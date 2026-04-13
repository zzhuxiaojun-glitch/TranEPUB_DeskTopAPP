# TranEPUB Desktop v1.0 — Windows 发布版

## 快速开始

### 方式一：已安装 Python（推荐）

如果电脑已安装 Python 3.10+，直接使用：

1. 双击 **`TranEPUB.bat`** → 自动打开浏览器
2. 在浏览器中操作：上传图片/选文件夹/输路径 → 生成 EPUB
3. 关闭：按 `Ctrl+C` 或关闭命令行窗口

### 方式二：免安装 Python

如果电脑没有 Python：

1. 双击 **`setup_python.bat`** → 自动下载内置 Python（约 20MB）
2. 下载完成后，双击 **`TranEPUB.bat`** 启动

---

## 功能一览

### Web UI 模式（双击 TranEPUB.bat）

| 标签页 | 功能 |
|--------|------|
| 📄 单本模式 | 拖拽图片 / 上传 ZIP → 生成一个 EPUB 下载 |
| 📚 批量模式 | 选择文件夹 / 上传多文件夹 ZIP → 批量生成 EPUB |
| 💻 本地路径 | 输入 Windows 路径（如 `C:\manga\作品`），EPUB 直接写入磁盘 |

### CLI 模式（双击 TranEPUB_CLI.bat）

```
TranEPUB_CLI.bat "C:\manga\作品"                          # 单本
TranEPUB_CLI.bat "C:\manga\合集" --batch                  # 批量
TranEPUB_CLI.bat "C:\manga\合集" --batch --author "作者"   # 指定作者
TranEPUB_CLI.bat "C:\manga\作品.zip" -o "C:\output"       # ZIP转EPUB
```

---

## 支持格式

- **输入**：JPG / JPEG / PNG / WebP / GIF / BMP / ZIP（含图片）
- **输出**：EPUB 3 固定布局（Fixed-Layout, pre-paginated）
- **翻页**：右→左（日漫）/ 左→右（韩漫/条漫）

---

## 文件说明

```
TranEPUB_DeskTopAPP_release/
├── TranEPUB.bat         ← 双击启动 Web UI
├── TranEPUB_CLI.bat     ← 命令行模式
├── setup_python.bat     ← 一键下载内置Python（无Python时使用）
├── app.py               # 主程序
├── epub_engine.py       # EPUB生成引擎
├── README.md            # 本文件
└── python/              # （运行setup后自动创建）内置Python
```

---

## 常见问题

**Q: 双击 TranEPUB.bat 报"未找到Python"**
A: 先双击 `setup_python.bat` 下载内置Python，或自行安装 Python 3.10+

**Q: 浏览器没有自动打开**
A: 手动访问 http://127.0.0.1:18920

**Q: 批量下载时浏览器提示"要下载多个文件"**
A: 点击"允许"即可

**Q: 本地路径模式报"路径不存在"**
A: 确认路径正确，支持 `C:\xxx` 格式和 `/mnt/c/xxx` 格式

**Q: WebP 图片尺寸显示不正确**
A: 运行 `pip install Pillow` 安装图片处理库（可选，JPG/PNG/GIF/BMP 无需）
