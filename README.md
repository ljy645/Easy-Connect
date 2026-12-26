# Easy Connect

在 Windows 上为不同应用选择网络出口。开启 Clash Verge Rev 的 TUN 后，可以让浏览器按订阅规则访问网站、让开发工具走代理，同时让微信直连。

**Windows x64 · Python 3.13 · PySide6 · 4.11**

## 界面展示

**应用分流** · 为每个应用选择出口，同时查看实时上传和下载速率。

![深色主题下的应用分流列表](docs/overview.png)

| 网络诊断 · 对比代理与直连出口 | 设置 · 调整主题、动效和托盘行为 |
| :---: | :---: |
| [![网站延迟与双出口信息](docs/diagnostics.png)](docs/diagnostics.png) | [![浅色主题下的设置页](docs/settings.png)](docs/settings.png) |

*点击图片查看大图。应用、速率、延迟和出口信息均为演示数据。*

## 开始使用

1. 安装并打开 [Clash Verge Rev](https://github.com/clash-verge-rev/clash-verge-rev)，加载自己的配置，开启虚拟网卡 TUN。
2. 按下方步骤运行 Easy Connect，在「应用分流」页点击「启动」。
3. 在「全部」里找到应用，选择分流方式。点星标可以将应用固定到「常用」。

| 选项 | 新连接的处理方式 |
| --- | --- |
| 智能 | 取消单独指定，优先继承可识别的父程序策略，否则按 Clash 规则处理 |
| 直连 | 使用本地网络出口 |
| 代理 | 跟随 Clash 的默认代理策略组 |
| 阻止 | 拒绝被 Clash 接管的连接 |

启动后会切换 Clash 的运行模式并启用进程识别。应用规则保存在本机，不改写订阅文件。切换时内核可能短暂重载，已有连接可能继续使用旧出口。

**需要撤销分流时，请先点「停止」。** 默认点 × 收起到托盘，直接退出程序也会保留内核正在使用的规则。

## 从源码运行

仓库只提供源码和构建资源。已在 Windows 11 x64、Python 3.13、Clash Verge Rev 2.6.0 上测试。程序依赖 Windows 命名管道及 Clash Verge Rev 的标准配置目录，不提供节点或订阅。

在项目目录打开 PowerShell，运行

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

### 测试与打包

完整测试使用默认安装路径下的 `C:\Program Files\Clash Verge\verge-mihomo.exe`。打包脚本会先运行单元测试，再生成独立的 `dist\EasyConnect.exe`。

```powershell
.\.venv\Scripts\Activate.ps1
python -m unittest -v
.\build.ps1 -OutputFolder dist
```

国旗和城市索引已随源码提供，无需另行下载。更多验证步骤见[使用说明](使用说明.md)。

## 诊断与隐私

- 应用列表显示实时速率，父程序汇总已继承策略的子进程。共享进程、短连接及未经过 Clash 的流量可能无法准确归属。
- 获取出口信息时会访问 IPinfo 和 IPIP。即使没有打开诊断页，应用列表也会在检测到 Clash 后查询出口并周期性更新。显示的 IP 是查询请求的出口，具体连接请在「实时连接」核对。
- 组织和自治域可通过 Clash 本机的 ASN 数据库补全。经纬度为近似位置。网站测试会连接你选择的目标。
- 设置、规则和会话记录存放在 `%LOCALAPPDATA%\EasyConnect`。反馈问题时，请先遮挡 IP、进程路径、域名和节点名，不要上传订阅或配置目录。

## 许可与致谢

原创代码使用 [MIT 许可证](LICENSE)。以下资源保留各自的许可及归属。

| 资源 | 来源与说明 |
| --- | --- |
| 国旗 | [flag-icons 7.3.2](https://github.com/lipis/flag-icons)，MIT，许可文件位于 `flags.zip` |
| 城市索引 | [GeoNames](https://www.geonames.org/) 数据经 geonamescache 1.3.0 筛选、取整，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，详见 `cities.zip` 内的声明 |
| 网站图标 | [Simple Icons](https://github.com/simple-icons/simple-icons) 的 SVG 路径及品牌标识，商标归各自所有者 |

依赖项见 [requirements.txt](requirements.txt)。本项目为独立工具，与 Clash Verge Rev、Mihomo 及所列应用品牌无隶属关系。
