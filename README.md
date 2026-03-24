# Resume Filter V2

智能简历筛选系统 v2.0 - 解决乱码、OCR、失败处理等问题

## 🚀 新特性

### 1. 智能文件名解码
- 自动识别并修复 GBK/UTF-8 编码乱码
- 支持中文文件名智能还原

### 2. 多路 OCR 支持
- **首选**: DeepSeek 多模态 OCR (AI视觉理解)
- **备用**: PaddleOCR (中文优化)
- **兜底**: Tesseract + pdf2image

### 3. 失败处理机制
- 失败文件自动归档
- 提供打包下载功能
- 失败名单 Excel 导出

### 4. 增强解析能力
- 图片 PDF 识别
- 扫描件文字提取
- 复杂排版解析
- 旧版 DOC 支持（含图片）

## 📦 安装

```bash
pip install -r requirements.txt
```

## 🔧 配置

1. 设置 DeepSeek API Key:
   - 在 `.streamlit/secrets.toml` 中配置
   - 或在环境变量中设置 `SILICONFLOW_API_KEY`

2. 可选：配置 OCR 参数

## 🚀 运行

```bash
streamlit run src/app.py
```

## 📁 项目结构

```
resume-filter-v2/
├── src/
│   ├── app.py                 # 主应用
│   ├── filename_decoder.py    # 文件名解码
│   ├── ocr_manager.py         # OCR 管理器
│   ├── file_parser.py         # 文件解析
│   └── utils.py               # 工具函数
├── requirements.txt           # 依赖
└── README.md
```
