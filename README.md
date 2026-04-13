# TranEPUB Desktop — 图片转 EPUB 桌面应用

## 功能介绍

**TranEPUB Desktop** 是一个本地运行的桌面应用，通过浏览器界面操作，将图片或压缩包转换为固定布局 EPUB 电子书。

### 三种操作模式

| 模式 | 说明 |
|------|------|
| 📄 **单本模式** | 上传多张图片或一个 ZIP → 生成一个 EPUB，浏览器下载 |
| 📚 **批量模式** | 选择文件夹或上传多文件夹 ZIP → 每个子文件夹分别生成 EPUB |
| 💻 **本地路径** | 直接输入 Windows/WSL 路径，服务器端处理，EPUB 直接写入磁盘 |

### 额外提供 CLI 命令行模式

无需浏览器，直接在终端操作。

### 核心特性

- **零依赖**：仅需 Python 3.10+，无需安装任何第三方库（Pillow 可选）
- **多格式支持**：JPG、PNG、WebP、GIF、BMP
- **固定布局 EPUB 3**：pre-paginated，每页一图，保持原始比例
- **RTL/LTR 翻页**：日漫右翻 / 韩漫左翻可选
- **自然排序**：1, 2, 10, 11（非字典序 1, 10, 11, 2）
- **Windows 路径自动转换**：`C:\xxx` 自动转为 `/mnt/c/xxx`
- **隐私安全**：所有处理在本机 127.0.0.1 完成，不联网

---

## 使用指南

### 环境要求

- **Python 3.10+**（Windows 或 WSL 均可）
- 浏览器（Chrome / Edge / Firefox）
- 可选：`pip install Pillow`（用于 WebP 图片尺寸检测，JPG/PNG/GIF/BMP 无需）

### 方法一：双击启动（Windows）

1. 双击 `启动TranEPUB.bat`
2. 浏览器自动打开 `http://127.0.0.1:18920`
3. 在 Web 界面操作
4. 关闭时按 `Ctrl+C` 或直接关闭命令行窗口

### 方法二：命令行启动

```bash
# 启动 Web UI 模式
python app.py

# CLI 模式 — 单本
python app.py --cli "C:\manga\作品A" --author "作者名" --dir rtl

# CLI 模式 — 批量（每个子文件夹→一个EPUB）
python app.py --cli "C:\manga\合集文件夹" --batch --author "作者名"

# CLI 模式 — ZIP 转 EPUB
python app.py --cli "C:\manga\作品.zip" --output "C:\output"
```

### Web UI 操作说明

#### 📄 单本模式

1. 切换到「单本模式」标签页
2. 上传图片（两种方式）：
   - **🖼️ 拖拽/选择多张图片** — 支持多选
   - **📦 上传 ZIP 压缩包** — 自动解压
3. 填写书名、作者、翻页方向
4. 点击「生成 EPUB」→ 自动下载

#### 📚 批量模式

1. 切换到「批量模式」标签页
2. 上传数据（两种方式）：
   - **📂 选择文件夹** — 选父目录，自动识别子文件夹
   - **📦 上传多文件夹 ZIP** — 每个顶层文件夹→一个 EPUB
3. 确认文件夹列表和图片数量
4. 点击「批量生成 EPUB」→ 依次下载

#### 💻 本地路径模式

最适合处理大批量文件（不走浏览器上传，直接读写磁盘）：

1. 切换到「本地路径」标签页
2. 输入路径（支持 Windows 格式 `C:\xxx\yyy` 或 WSL 格式 `/mnt/c/xxx`）
3. 选择模式：
   - **单本** — 该文件夹所有图片→一个 EPUB
   - **批量** — 每个子文件夹→一个 EPUB
   - **ZIP** — ZIP 文件→EPUB
4. 点击「生成 EPUB」→ EPUB 直接写入磁盘（默认输出到同目录）

### CLI 参数说明

```
python app.py --cli <path> [options]

必选:
  path              图片文件夹 或 ZIP 文件路径

可选:
  -o, --output DIR  输出目录（默认：同目录）
  -a, --author NAME 作者名
  -d, --dir rtl|ltr 翻页方向（默认：rtl 日漫右翻）
  -b, --batch       批量模式：每个子文件夹→一个 EPUB
```

---

## 文件结构

```
TranEPUB_DeskTopAPP/
├── app.py              # 主程序（Web 服务器 + CLI）
├── epub_engine.py      # EPUB 3 生成引擎
├── 启动TranEPUB.bat    # Windows 双击启动
└── README.md           # 本文件
```

---

## 与 Chrome 插件版的区别

| 特性 | 桌面版 | Chrome 插件版 |
|------|--------|---------------|
| 安装方式 | Python 脚本 | Chrome 扩展 |
| 本地路径直接读写 | ✅ 支持 | ❌ 不支持 |
| 大文件处理 | ✅ 无限制 | ⚠️ 受浏览器内存限制 |
| CLI 命令行 | ✅ 支持 | ❌ |
| 离线使用 | ✅ | ✅ |
| 无需安装 Python | ❌ | ✅ |

**建议**：大批量转换（几十个文件夹）用桌面版的「本地路径」模式最快；少量快速转换用 Chrome 插件版更方便。
