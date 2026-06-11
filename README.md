# 条码查询工具

手机网页扫码后，按条码中的货件编码读取 `package_list` 下的装箱单，再用 SKU 和 ASIN 匹配 `产品信息.csv`，最终显示 `颜色-套装类型`。

## 启动

```bash
python3 main.py
```

默认端口是 `8000`。启动后电脑端可以访问：

```text
http://127.0.0.1:8000
```

## 手机访问

手机浏览器调用摄像头通常需要 HTTPS。最低成本测试方式是先启动本工具，再用 `cloudflared` 或 `ngrok` 把本机服务临时暴露成 HTTPS 地址：

```bash
cloudflared tunnel --url http://localhost:8000
```

或：

```bash
ngrok http 8000
```

然后把生成的 HTTPS 地址发给团队成员。

如果只在同一个 Wi-Fi 内使用，也可以用本地 HTTPS 证书启动：

```bash
python3 main.py --https --port 8443
```

手机访问：

```text
https://你的电脑局域网IP:8443
```

注意：自签证书需要先在手机上安装并信任，否则浏览器仍然不会把页面当作安全环境，摄像头权限可能继续被拦截。

## 查询接口

示例：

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
