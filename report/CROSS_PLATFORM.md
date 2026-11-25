# 跨平台实跑记录（同一份 zip，Windows 与 Ubuntu 各跑一遍）

## 传输方式

交付包先在 Windows 侧打成 `quote2809.zip`，经本机 HTTP 服务（192.168.112.1:8899）
下载到 Ubuntu 虚拟机（192.168.112.128）。两侧 zip 的 sha256 完全一致：

```
ec21120974065316233827f7f18507c537d4b2a716b92f65636144d880ef6d58  quote2809.zip
```

## 结果对照

| 检查项 | Windows 11 / Python 3.11.7 | Ubuntu 24.04.5 / Python 3.12.3 |
| --- | --- | --- |
| pypdf | 6.19.0 | 7.1.1 |
| pytest | 9.1.1 | 7.4.4 |
| reportlab / fpdf | 未安装 | 未安装 |
| SHA256SUMS 逐条复核 | 49/49 OK | **49/49 OK** |
| 其中 PDF 文件校验 | 6/6 OK | **6/6 OK** |
| `tools/gen.py` | rc=0 | rc=0 |
| `tools/verify.py` | **32/32 PASS** | **32/32 PASS** |
| `pytest tests -q` | 通过（7 项） | **7 passed** |
| AC1 三方金额相等 | 6/6 组 | 6/6 组 |
| AC2 报价编号 / 有效期 / 总价 / 分期 | 6/6 份全提取到 | 6/6 份全提取到 |
| AC2 交叉验证（自研 vs pypdf） | 非空行完全一致 | 非空行完全一致 |
| AC3 夹带自定义单价 | 422 CUSTOM_PRICE_NOT_ALLOWED | 完全相同 |
| AC4 规则表版本号 | v1（记录/接口/PDF 三处） | 完全相同 |
| 四舍五入方向 | 1301224.5 → 1301225 | 1301224.5 → 1301225 |
| PDF 重跑 gen 后字节 | 幂等（md5 不变） | 幂等（md5 不变） |
| PII 扫描 | scanned=43 hits=0 | scanned=43 hits=0 |
| 包内可校验文件数 | 50 | 50 |

## ★ PDF 是「字节可复现」的，这一点值得单独说

本包**没有**用 reportlab / fpdf（两台机器都没装），而是用 `pkg/pdfwriter.py` 手写 PDF 1.4：
内容流不压缩、对象顺序固定、`/CreationDate` 写成常量、只用 Helvetica 标准字体。

结果是 6 份 PDF 都进了 `SHA256SUMS.txt`，并且：

- Windows 侧生成 → Ubuntu 侧 `sha256sum -c` **6/6 OK**（说明两侧 PDF 逐字节相同）；
- 各自重跑 `tools/gen.py` 后 PDF 的 md5 不变（`d8c52662…` / `d185949c…`）；
- `selfcheck` 的「解压到全新目录重跑 gen 后校验和」49 条**全部一致**。

对比上一单（2757）里 xlsx 必须排除在 SHA256SUMS 之外的情况——差别在于
**xlsx 的字节由 openpyxl 决定（zip 容器带本地时间），而 PDF 的字节完全由我们的代码决定**。
所以「能不能进校验和」取决于产出物是否受我们控制，不是格式本身的问题。

## ★ 关于 Playwright 的边界（必须讲清）

工单写的页面操作是 Playwright。**本机与目标机都没有 playwright，也没有浏览器**。

所以本包把报价页做成 `pkg/page.py` 的**服务端渲染 HTML**，再用「读 `#total-cents` 的 textContent」
的方式（`read_total_cents`，按 id 定位、取不到就抛错而不是返回 0）把金额读出来。

这在证据强度上的差别：
- **能证明**：页面所展示的金额字符串、preview 接口返回值、期望 JSON 三者逐分相等（渲染与算价没有错位/精度丢失）；
- **不能证明**：真实浏览器里的 DOM 与 JS 交互、点击档位的联动行为。

README 与 ACCEPTANCE 里都按这个口径写，不把「服务端渲染一致」说成「Playwright 已跑通」。

## 两个平台的原始日志

- `report/windows_run.log` —— Windows 侧完整输出
- `report/ubuntu_run.log` —— Ubuntu 侧完整输出（原样传回，sha256 `5e1568b85cb48640dca38678b960a978d6efd8293a8bbd97451eff1adb4d4cc9`，与虚拟机内文件逐字节一致）

> `report/` 是打包时的快照，按约定不参与 `SHA256SUMS.txt` 校验。
