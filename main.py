from __future__ import annotations

import argparse
import csv
import json
import re
import socket
import ssl
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse


ROOT = Path(__file__).resolve().parent
PACKAGE_DIR = ROOT / "package_list"
PRODUCT_FILE = ROOT / "产品信息.csv"
STATIC_DIR = ROOT / "static"
BOX_CODE_RE = re.compile(r"^(?P<shipment>.+)(?P<box>U\d{6})$")

COLOR_LABELS = {
    "白": "白色",
    "灰": "灰色",
    "黄": "黄色",
    "蓝": "蓝色",
    "绿": "绿色",
    "紫": "紫色",
    "黑": "黑色",
    "红": "红色",
}


class LookupErrorWithMessage(Exception):
    pass


def clean(value: str | None) -> str:
    return (value or "").strip().strip("\ufeff")


def parse_box_code(raw_code: str) -> tuple[str, str, str]:
    code = clean(raw_code).upper()
    match = BOX_CODE_RE.match(code)
    if not match:
        raise LookupErrorWithMessage("条码格式不符合 FBA...U000000")
    return code, match.group("shipment"), match.group("box")


def find_package_row(full_code: str, shipment_code: str) -> dict[str, str]:
    package_file = PACKAGE_DIR / f"{shipment_code}.csv"
    if not package_file.exists():
        raise LookupErrorWithMessage(f"未找到装箱单：{shipment_code}.csv")

    with package_file.open("r", encoding="utf-8-sig", newline="") as file_obj:
        rows = csv.reader(file_obj)
        headers: list[str] | None = None
        indexes: dict[str, int] = {}
        warehouse = ""
        row_number = 0

        for row in rows:
            row_number += 1
            values = [clean(cell) for cell in row]
            if not values or not any(values):
                continue

            if row_number == 3 and len(values) > 1:
                shipment_name = values[1]
                warehouse = shipment_name.rsplit("-", 1)[-1].strip() if "-" in shipment_name else ""

            if headers is None:
                if values[0] == "SKU" and "ASIN" in values and "箱号" in values:
                    headers = values
                    indexes = {header: idx for idx, header in enumerate(headers)}
                continue

            sku = values[indexes["SKU"]] if len(values) > indexes["SKU"] else ""
            asin = values[indexes["ASIN"]] if len(values) > indexes["ASIN"] else ""
            box_cell = values[indexes["箱号"]] if len(values) > indexes["箱号"] else ""
            box_codes = [clean(item).upper() for item in box_cell.split(",")]
            if full_code in box_codes:
                return {
                    "sku": sku,
                    "asin": asin,
                    "warehouse": warehouse,
                    "package_file": str(package_file.relative_to(ROOT)),
                }

    raise LookupErrorWithMessage("装箱单中未匹配到该箱号")


def find_product_label(sku: str, asin: str) -> dict[str, str]:
    if not PRODUCT_FILE.exists():
        raise LookupErrorWithMessage("未找到产品信息.csv")

    with PRODUCT_FILE.open("r", encoding="utf-8-sig", newline="") as file_obj:
        for row in csv.DictReader(file_obj):
            row_sku = clean(row.get("SKU"))
            row_asin = clean(row.get("ASIN"))
            if row_sku == sku and row_asin == asin:
                color = clean(row.get("颜色"))
                set_type = clean(row.get("套装类型"))
                color_label = COLOR_LABELS.get(color, color)
                return {
                    "color": color,
                    "color_label": color_label,
                    "set_type": set_type,
                    "label": f"{color_label}-{set_type}",
                }

    raise LookupErrorWithMessage("产品信息中未匹配到 SKU 和 ASIN")


def lookup_code(raw_code: str) -> dict[str, object]:
    full_code, shipment_code, box_no = parse_box_code(raw_code)
    package_row = find_package_row(full_code, shipment_code)
    product = find_product_label(package_row["sku"], package_row["asin"])
    return {
        "ok": True,
        "code": full_code,
        "shipment_code": shipment_code,
        "box_no": box_no,
        "sku": package_row["sku"],
        "asin": package_row["asin"],
        "warehouse": package_row["warehouse"],
        "package_file": package_row["package_file"],
        **product,
    }


def make_json_response(payload: dict[str, object], status: HTTPStatus = HTTPStatus.OK) -> bytes:
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


class LabelHelperHandler(BaseHTTPRequestHandler):
    server_version = "LabelHelper/0.1"

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self.send_json({"ok": True})
            return
        if parsed.path == "/api/lookup":
            self.handle_lookup(parsed.query)
            return
        self.serve_static(parsed.path)

    def handle_lookup(self, query: str) -> None:
        params = parse_qs(query)
        raw_code = params.get("code", [""])[0]
        raw_code = unquote(raw_code)
        if not clean(raw_code):
            self.send_json({"ok": False, "message": "缺少条码"}, HTTPStatus.BAD_REQUEST)
            return

        try:
            self.send_json(lookup_code(raw_code))
        except LookupErrorWithMessage as exc:
            self.send_json({"ok": False, "message": str(exc), "code": clean(raw_code).upper()}, HTTPStatus.NOT_FOUND)
        except Exception as exc:
            self.send_json({"ok": False, "message": f"查询失败：{exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def serve_static(self, request_path: str) -> None:
        if request_path in {"", "/"}:
            file_path = STATIC_DIR / "index.html"
        else:
            relative = request_path.lstrip("/")
            file_path = (STATIC_DIR / relative).resolve()
            if not file_path.is_relative_to(STATIC_DIR.resolve()):
                self.send_error(HTTPStatus.FORBIDDEN)
                return

        if not file_path.exists() or not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        content_type = "text/html; charset=utf-8"
        if file_path.suffix == ".css":
            content_type = "text/css; charset=utf-8"
        elif file_path.suffix == ".js":
            content_type = "application/javascript; charset=utf-8"
        elif file_path.suffix == ".crt":
            content_type = "application/x-x509-ca-cert"

        content = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, payload: dict[str, object], status: HTTPStatus = HTTPStatus.OK) -> None:
        content = make_json_response(payload, status)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format: str, *args: object) -> None:
        print(f"{self.address_string()} - {format % args}")


def get_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def main() -> None:
    parser = argparse.ArgumentParser(description="本地条码查询工具")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--https", action="store_true", help="启用 HTTPS")
    parser.add_argument("--cert", default=str(ROOT / "certs" / "label-helper.crt"))
    parser.add_argument("--key", default=str(ROOT / "certs" / "label-helper.key"))
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), LabelHelperHandler)
    if args.https:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certfile=args.cert, keyfile=args.key)
        server.socket = context.wrap_socket(server.socket, server_side=True)

    lan_ip = get_lan_ip()
    scheme = "https" if args.https else "http"
    print(f"服务已启动：{scheme}://127.0.0.1:{args.port}")
    print(f"局域网访问：{scheme}://{lan_ip}:{args.port}")
    if not args.https:
        print("手机摄像头通常需要 HTTPS；手机测试建议配合 cloudflared/ngrok 或启用 --https。")
    server.serve_forever()


if __name__ == "__main__":
    main()
