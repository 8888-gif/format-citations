# format-citations

`format-citations` 是一个 Codex skill，用于根据论文标题、DOI、PDF/DOCX/PPTX 文件路径、BibTeX/RIS 片段或其他文献信息，自动获取论文元数据并生成常用引用格式。

## 功能

- 根据 DOI 查询 Crossref 元数据。
- 根据论文标题进行 Crossref 模糊检索。
- 支持解析 BibTeX 和 RIS 文本。
- 支持通过 PDF/DOCX/PPTX/TXT 文件辅助检索；DOCX/PPTX 使用内置解析，PDF 会优先使用可选解析包读取元数据和正文。
- 默认输出 APA 7、MLA 9、Chicago、IEEE、GB/T 7714、BibTeX、RIS 格式。
- 在标题模糊匹配时提示用户核对 DOI、年份和期刊，避免误用同名论文或转载记录。

## 文件结构

```text
format-citations/
├── SKILL.md
├── README.md
├── 文件说明.md
├── agents/
│   └── openai.yaml
├── references/
│   └── style-notes.md
└── scripts/
    └── citation_formatter.py
```

## 文件说明

- `SKILL.md`：Codex skill 的核心说明文件，定义触发场景、工作流程和默认输出格式。
- `scripts/citation_formatter.py`：引用格式生成脚本，负责检索元数据并输出多种引用格式。
- `references/style-notes.md`：引用格式规则备忘，包含 APA、MLA、Chicago、IEEE、GB/T 7714 等格式要点。
- `agents/openai.yaml`：Codex skill 的界面元数据。
- `文件说明.md`：中文文件说明。

## 使用方法

在 skill 目录下运行：

```powershell
python scripts/citation_formatter.py --doi "10.1038/nature14539"
```

根据论文标题生成引用：

```powershell
python scripts/citation_formatter.py --title "Attention Is All You Need"
```

根据 PDF 文件路径生成引用：

```powershell
python scripts/citation_formatter.py --file "C:\path\paper.pdf"
```

根据 Word 或 PowerPoint 文件路径生成引用：

```powershell
python scripts/citation_formatter.py --file "C:\path\paper.docx"
python scripts/citation_formatter.py --file "C:\path\slides.pptx"
```

只输出指定格式：

```powershell
python scripts/citation_formatter.py --doi "10.1038/nature14539" --style apa,ieee,gbt,bibtex
```

## 输出格式

默认输出以下格式：

- APA 7
- MLA 9
- Chicago
- IEEE
- GB/T 7714
- BibTeX
- RIS

## 注意事项

- DOI 查询结果通常最可靠。
- 只有论文标题时，检索结果可能是模糊匹配，需要核对 DOI、年份、期刊或会议名称。
- 脚本不会编造缺失的作者、页码、期号、出版社或 DOI。
- DOCX/PPTX/TXT 解析使用 Python 标准库；PDF 解析建议安装 `requirements.txt` 中的 `pypdf`、`pdfplumber`、`PyMuPDF`。

安装可选 PDF 解析依赖：

```powershell
python -m pip install -r requirements.txt
```

## Codex 调用示例

```text
Use $format-citations to format this paper citation in APA, MLA, Chicago, IEEE, GB/T 7714, BibTeX, and RIS.
```
