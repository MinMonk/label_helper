# 条码查询工具

手机网页扫码后，按条码中的货件编码读取 `package_list` 下的装箱单，再用 SKU 和 ASIN 匹配 `产品信息.csv`，最终显示 `颜色-套装类型`。

## 目录说明

```text
main.py                 服务端程序
static/index.html       扫码查询页面
产品信息.csv             SKU/ASIN 对应的颜色和套装类型
package_list/*.csv      各货件装箱单
certs/                  本地 HTTPS 证书，仅局域网自签证书模式使用
starup.sh               一键启动本地服务并生成公网访问地址
shutdown.sh             停止本地服务和 Cloudflare Tunnel
```

## 运行依赖

系统依赖：

```bash
python3 --version
cloudflared --version
```

本项目只使用 Python 标准库，不需要安装额外 Python 包。

如果没有 `cloudflared`，在 macOS 上可以用 Homebrew 安装：

```bash
HOMEBREW_NO_AUTO_UPDATE=1 brew install cloudflared
```

如果脚本没有执行权限，执行一次：

```bash
chmod +x starup.sh shutdown.sh
```

## 一键公网启动

推荐使用脚本启动：

```bash
cd /Users/monk/repository/git/python/label_helper
./starup.sh
```

脚本会自动完成这些步骤：

1. 启动 `python3 main.py --host 0.0.0.0 --port 8000`
2. 等待 `http://127.0.0.1:8000/api/health` 正常响应
3. 启动 `cloudflared tunnel --url http://127.0.0.1:8000`
4. 在终端输出 `https://...trycloudflare.com` 公网地址

把终端里出现的 `https://...trycloudflare.com` 发给仓库同事即可访问。手机扫码需要 HTTPS，这个 Cloudflare 地址已经是 HTTPS。

注意：这个公网地址是临时地址，关闭 `cloudflared` 后会失效，下次重启会生成新的地址。电脑不能关机，终端窗口也要保持运行。

## 停止服务

如果 `starup.sh` 正在前台运行，直接按：

```text
Ctrl+C
```

也可以在另一个终端中执行：

```bash
cd /Users/monk/repository/git/python/label_helper
./shutdown.sh
```

`shutdown.sh` 会停止转发到 `8000` 端口的 Cloudflare Tunnel，并停止监听 `8000` 端口的 `main.py` 服务。

如果你使用了其他端口，启动和停止时都传同一个 `PORT`：

```bash
PORT=9000 ./starup.sh
PORT=9000 ./shutdown.sh
```

## 本地启动

只在电脑本机测试时，可以直接运行：

```bash
python3 main.py
```

默认端口是 `8000`，电脑端访问：

```text
http://127.0.0.1:8000
```

如果只在同一个 Wi-Fi 内使用，也可以用本地 HTTPS 证书启动：

```bash
python3 main.py --https --port 8443
```

手机访问：

```text
https://你的电脑局域网IP:8443
```

自签证书需要先在手机上安装并信任，否则浏览器仍然不会把页面当作安全环境，摄像头权限可能继续被拦截。

## 查询接口

健康检查：

```text
/api/health
```

条码查询示例：

```text
/api/lookup?code=FBA19FT9Z3XRU000043
```

成功时返回：

```json
{
  "ok": true,
  "label": "黄色-四毛巾"
}
```
