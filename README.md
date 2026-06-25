# crawlerAiagent

`crawlerAiagent` 是一个用于招聘岗位信息采集与岗位匹配打分的爬虫项目。项目主要流程包括：招聘官网职位 URL 抓取、职位详情内容抓取、岗位信息打分与结果保存。

## 项目功能

本项目主要完成以下工作：

1. 从招聘官网抓取职位详情页 URL；
2. 根据职位 URL 抓取岗位详细信息；
3. 对抓取到的岗位信息进行分析和打分；
4. 将结果保存到本地文件中，便于后续查看和筛选。

## 项目结构

```text
crawlerAiagent/
├── 配置文件/
│   └── next_page.txt          # 下一页按钮相关配置
├── rate_data/                 # 数据保存目录
├── cluster20260427.txt        # 聚类或文本相关数据文件
├── next_page.txt              # 下一页配置文件
├── crawl_url.py               # 抓取职位 URL 的主要脚本
├── crawl_json.py              # 通过 JSON 接口抓取职位 URL 的脚本
├── crawl_content.py           # 根据职位 URL 抓取岗位详细信息
├── job_rate.py                # 对岗位信息进行打分
├── README.md                  # 项目说明文件
└── .gitignore                 # Git 忽略文件配置
```

## 工作流程

项目整体流程如下：

```text
招聘官网
   ↓
抓取职位 URL
   ↓
抓取职位详情内容
   ↓
岗位信息打分
   ↓
保存结果文件
```

具体分为三步。

### 第一步：抓取职位 URL

职位 URL 抓取主要有两种方式：

#### 方式一：使用 `crawl_url.py`

这是项目中主要使用的抓取方式。

```bash
python crawl_url.py
```

`crawl_url.py` 会进入招聘官网页面，自动抓取职位详情页的 URL。

需要注意的是，不同公司招聘官网的页面结构可能不同，尤其是“下一页”按钮的位置、名称、元素属性可能都不一样。因此在使用 `crawl_url.py` 时，需要根据不同官网手动调整下一页按钮的定位逻辑。

项目中提供了 `next_page.txt` 配置文件，用于保存或辅助记录不同网站的下一页按钮相关信息。实际使用时，需要结合目标招聘网站的页面结构，在 `crawl_url.py` 中进行对应修改。

常见需要修改的地方包括：

```python
# 下一页按钮文本
# 下一页按钮 XPath
# 下一页按钮 CSS Selector
# 翻页等待时间
# 页面加载方式
```

#### 方式二：使用 `crawl_json.py`

如果目标招聘官网的数据是通过接口返回的 JSON 数据，可以使用：

```bash
python crawl_json.py
```

这种方式适合招聘网站存在可直接请求的接口时使用。相比页面爬取，接口方式通常更加稳定，但需要先分析网页请求，找到对应的 JSON 接口地址和参数。

## 第二步：抓取职位详情内容

完成职位 URL 抓取后，使用 `crawl_content.py` 根据上一步获取到的职位 URL 抓取岗位详情信息。

```bash
python crawl_content.py
```

该脚本主要负责进入每一个职位详情页，并提取岗位相关内容，例如：

```text
职位名称
公司名称
工作地点
岗位职责
任职要求
职位描述
发布时间
岗位链接
```

具体字段以脚本中的提取逻辑为准。

## 第三步：岗位信息打分

职位信息抓取完成后，使用 `job_rate.py` 对岗位信息进行打分。

```bash
python job_rate.py
```

该脚本会根据岗位信息内容进行分析，并生成对应的评分结果。

评分结果通常会保存到 `rate_data/` 目录下，具体文件名以代码中设置的输出路径为准。

## 运行环境

建议使用 Python 虚拟环境运行项目。

### 创建并激活环境

```bash
conda create -n agent python=3.10
conda activate agent
```

如果已经有环境，可以直接激活：

```bash
conda activate agent
```

### 安装依赖

如果项目中已有 `requirements.txt`，可以执行：

```bash
pip install -r requirements.txt
```

如果没有 `requirements.txt`，可以根据代码中使用到的库手动安装，例如：

```bash
pip install pandas openpyxl requests beautifulsoup4 selenium
```

如果使用浏览器自动化爬取，还需要保证本机已经安装对应浏览器以及浏览器驱动。

## 使用步骤

推荐按照以下顺序运行：

```bash
# 1. 抓取职位 URL
python crawl_url.py

# 或者使用 JSON 接口方式抓取
python crawl_json.py

# 2. 根据 URL 抓取职位详情
python crawl_content.py

# 3. 对职位信息进行打分
python job_rate.py
```

## 配置说明

### `next_page.txt`

`next_page.txt` 用于记录招聘官网中“下一页”按钮的相关信息。

由于不同公司的招聘官网结构不同，下一页按钮可能存在以下差异：

```text
按钮文字不同，例如：下一页、Next、Load More、查看更多
按钮位置不同
按钮 class 名不同
按钮 XPath 不同
部分网站使用滚动加载而不是按钮翻页
```

因此，在爬取新公司官网时，需要先打开浏览器开发者工具，查看下一页按钮的 HTML 结构，然后根据实际情况修改 `crawl_url.py` 中对应的定位代码。

## 数据保存说明

项目运行过程中生成的数据通常保存在 `rate_data/` 目录下。

可能包括：

```text
职位 URL 文件
职位详情文件
岗位评分结果文件
失败任务记录文件
```

如果运行后没有看到结果文件，可以检查以下几点：

1. 当前工作目录是否是项目根目录；
2. `rate_data/` 文件夹是否存在；
3. 输出文件路径是否写对；
4. Excel 文件是否正在被打开；
5. `.gitignore` 是否忽略了 `.xlsx`、`.csv`、`.json` 等数据文件。

## Git 提交说明

本项目中的 `.gitignore` 已经忽略了部分运行结果文件，例如：

```text
*.xlsx
*.xls
*.csv
*.json
```

因此，默认情况下，爬取结果和评分结果不会被提交到 GitHub。

如果需要提交某个结果文件，需要修改 `.gitignore`，或者使用强制添加命令：

```bash
git add -f rate_data/文件名.xlsx
```

一般情况下，建议只提交代码文件和说明文件，不提交大量爬取结果数据。

## 注意事项

1. 不同招聘官网页面结构差异较大，爬取前需要先分析网页结构；
2. 使用 `crawl_url.py` 时，需要重点检查下一页按钮定位是否正确；
3. 如果网站使用接口返回数据，可以优先考虑使用 `crawl_json.py`；
4. 抓取过程中建议设置合理的等待时间，避免请求过快；
5. 写入 Excel 文件前，请先关闭正在打开的 Excel 文件；
6. 如果目标网站页面加载较慢，需要适当增加等待时间；
7. 本项目仅用于学习和研究，请遵守目标网站的使用规则。

## 项目流程总结

```text
1. 使用 crawl_url.py 或 crawl_json.py 抓取职位 URL
2. 使用 crawl_content.py 抓取职位详情信息
3. 使用 job_rate.py 对岗位信息进行打分
4. 将结果保存到 rate_data 目录
```

## 作者

本项目用于招聘岗位信息采集、岗位内容分析与岗位评分实验。
