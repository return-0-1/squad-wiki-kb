# Squad Wiki Knowledge Base

从 [Squad Fandom Wiki](https://squad.fandom.com/wiki/Squad_Wiki) 批量提取 Markdown 知识库的工具。

## 功能

- 通过 MediaWiki API 获取已渲染 HTML（模板/Infobox/Tabber 已展开）
- 自动清洗 Fandom 特有元素（编辑链接、navbox、广告等）
- 嵌套表格自动提取（如武器 Sway/Recoil 数据）
- Gallery 纯图片段落自动删除
- 翻译页面自动过滤（/fr /de /zh 等）
- 单页/分类/全站 三级提取
- 并发下载 + 断点续传

## 快速开始

```bash
pip install -r requirements.txt

# 提取单个分类
python extract_concurrent.py Kits

# 提取全站（42 个分类，约 900 页，需 10-15 分钟）
python extract_concurrent.py

# 从指定分类开始（断点续传）
python extract_concurrent.py Maps
```

## 输出结构

```
squad-wiki-kb/
├── Weapons/          # 每个分类一个目录，内含独立 .md 文件
├── Vehicles/
├── Gameplay/
├── ...
└── _merged/          # 合并版：每个分类一个 .md 文件
    ├── Weapons.md
    ├── Vehicles.md
    └── ...
```

每篇 Markdown 包含 YAML frontmatter（标题 + 源 URL），保留内部 wiki 链接格式。

## 技术细节

- **API**: MediaWiki `action=parse` 获取已渲染 HTML
- **清洗**: BeautifulSoup 去除 Fandom 特有元素
- **转换**: markdownify (HTML → Markdown)
- **并发**: ThreadPoolExecutor，默认 2 workers
- **输出**: UTF-8 Markdown，YAML frontmatter

## 已知限制

- 图片不提取（Fandom 图片需额外处理）
- 部分 Fandom Tabber 内容可能合并展示
- 依赖 Fandom API 可用性（无 Cloudflare 拦截）

## License

MIT
