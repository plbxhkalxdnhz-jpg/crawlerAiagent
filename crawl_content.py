import json
import re
import os
from google.genai import types
from pydantic import BaseModel
from google import genai
import pandas as pd
from playwright.sync_api import sync_playwright
from datetime import datetime
import time



# ================= 配置区域 =================
# 正确的全局配置方式：初始化 Client
client = genai.Client(
    api_key="xxxxxxxxxxxxx"
)


# ================= 数据结构定义 =================
class JobInfo(BaseModel):
    job_id: str
    job_title: str
    location: str
    area: str
    date_posted: str
    posting_url: str
    description: str
    job_description: str
    required_skills: str
    preferred_skills: str
    pay_range: str
    benefits: str
    open_closed: str


def fetch_url_content_rendered(url):
    """使用真实浏览器内核抓取展示出的网页文本"""
    with sync_playwright() as p:
        user_data_dir = f"./chrome/user_data_merck"  # 建议按公司名隔离，也可统一用一个目录
        browser = p.chromium.launch_persistent_context(
            user_data_dir,
            headless=True,  # 设为 False 可以看到实时操作
            args=['--disable-blink-features=AutomationControlled'],  # 可选，减少被检测的风险
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        )
        page = browser.new_page()
        try:
            # 1. 把 wait_until 改为 "domcontentloaded" (只要基础HTML加载完就放行)
            # 2. 把 timeout 稍微调大一点以防网络卡顿
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            # 2. 智能等待：通常职位标题会用 <h1> 标签，我们等待网页出现 <h1>
            # 如果 10 秒内 <h1> 还没出来，说明可能真的慢，忽略错误继续往下走
            try:
                page.wait_for_selector("h1", timeout=10000)
            except Exception:
                pass
                # 3. 强行等待 3 秒钟（3000毫秒），让页面的 JavaScript 有时间把职位详情渲染出来
            page.wait_for_timeout(3000)
            # 3. 缩小提取范围，过滤导航和页脚噪音
            # 我们依次尝试寻找网页的主体容器：main标签 -> role="main" -> 文章article -> 最后才是全体body
            target_selector = "body"  # 默认兜底方案
            for selector in ["main", "[role='main']", "article", ".job-description", "#content"]:
                if page.locator(selector).count() > 0:
                    target_selector = selector
                    break  # 找到了更精确的主体容器，停止寻找
            # 直接通过浏览器的 API 获取整个 body 中可见的 innerText
            if company_name == "merck":
                target_selector = "body"
            if company_name == "boehringer_ingelheim":
                job_container_selector = "bi-job-posting.hydrated"
                try:
                    # 等待组件渲染（增加超时等待，防止网络慢）
                    page.wait_for_selector(job_container_selector, state="visible", timeout=15000)

                    # 2. 针对性选择：获取该组件内部的 .main-content
                    # Playwright 会自动穿透 bi-job-posting 的 shadow-root
                    main_content_locator = page.locator("bi-job-posting .main-content")

                    if main_content_locator.count() > 0:
                        # 获取所有可见文本
                        visible_text = main_content_locator.first.inner_text()
                        print("成功获取到职位详情文本")
                        return visible_text
                    else:
                        # 兜底方案：如果 .main-content 没出来，尝试抓整个组件的文本
                        visible_text = page.locator("bi-job-posting").first.inner_text()
                        return visible_text
                except Exception as e:
                    print(f"获取详情失败: {e}")
            if company_name == "Thermo Fisher Scientific":
                # 更加精准的定位器
                target_selector = "div[data-ph-at-id='jobdescription-text']"

                try:
                    # 1. 等待页面加载（不建议只依赖 networkidle，因为有些统计脚本会持续发请求）
                    page.wait_for_load_state("domcontentloaded")

                    # 2. 模拟真实用户向下滚动的过程（触发懒加载）
                    # 有些网站检测到快速跳转到底部会失效，所以我们分段滚动
                    found = False
                    for i in range(5):  # 最多向下滚动5次
                        # 检查元素是否已经在 DOM 中（不管它是否在视口内）
                        container = page.locator(target_selector).first
                        if container.count() > 0:
                            print(f"找到目标容器，正在尝试滚动到该位置...")
                            container.scroll_into_view_if_needed()
                            # 滚动后再等一秒让内容渲染
                            page.wait_for_timeout(1000)
                            found = True
                            break
                        # 如果没找到，向下滚动 800 像素
                        print(f"未发现容器，执行第 {i + 1} 次向下滚动...")
                        page.mouse.wheel(0, 800)
                        page.wait_for_timeout(1000)  # 等待渲染

                    if not found:
                        # 最后的挣扎：直接滚到底部试试
                        page.keyboard.press("End")
                        page.wait_for_timeout(2000)
                    # 3. 定位容器并等待其变为可见状态
                    container = page.locator(target_selector).first
                    # 显式等待元素可见，并且等待它内部确实有了实质性内容（text长度大于0）
                    container.wait_for(state="visible", timeout=20000)

                    # 4. 循环重试获取内容（应对那种 DOM 先出来但内容后注入的情况）
                    visible_text = ""
                    for _ in range(10):  # 最多重试10次，每次间隔500ms
                        # inner_text() 是最接近用户肉眼所见的提取方式
                        visible_text = container.inner_text().strip()
                        if len(visible_text) > 50:  # 假设职位描述至少应有50个字
                            break
                        page.wait_for_timeout(500)

                    # 5. 如果 inner_text 还是拿不到，使用 evaluate 执行 JS 直接获取
                    if not visible_text:
                        visible_text = page.evaluate(
                            "(selector) => document.querySelector(selector)?.innerText",
                            target_selector
                        )

                    # 6. 最后的兜底：全量提取（包括隐藏内容）
                    if not visible_text:
                        visible_text = container.text_content()

                    if visible_text:
                        print(f"成功提取，长度: {len(visible_text)}")
                        return visible_text.strip()
                    else:
                        print("内容为空，准备截图调试")
                        page.screenshot(path="debug_empty_content.png")
                        return None

                except Exception as e:
                    print(f"操作失败: {e}")
                    page.screenshot(path="debug_exception.png")
                    return None
            # 4. 提取该容器内的纯文本
            visible_text = page.locator(target_selector).first.inner_text()
            # print(visible_text)
            return visible_text
        except Exception as e:
            print(f"Error fetching URL {url}: {e}")
            print(f"提取失败: {e}")
            return None
        finally:
            browser.close()


# ================= Gemini 处理函数 =================
def analyze_job_with_gemini(url, html_content):
    """调用 Gemini 处理信息"""

    # 通用的 Prompt
    # ！！！注意⚠️：对某些公司进行特殊的prompt处理，对于获取job_id！！！
    # Stryker Corporation: looking for 'Req ID',
    # AECOM: looking for 'ReqID',
    prompt = f"""
    You are a professional job market data analyst. Your task is to extract job information from the provided raw text content of a webpage. 

    # Restrictions

1. **Strict Reproduction**: Extract information only from the provided [raw text of the web page]. Do not fabricate, speculate, or use external knowledge.

2. **Missing Values:** If a field is not found in the text, use an empty string "" as the value.

3. **Output Format:** You must output a valid JSON object that conforms to the provided pattern.

# Field Definitions and Extraction Rules

- **job_id:** The unique identifier for the job should be searched first in the webpage information; if not found there, then the job URL should be searched. This field cannot be empty.

- **job_title:** The official name of the job.

- **location:** The primary city, state/province, or country/region where the job is located.

- **area:** You need to categorize areas by "location". Area must be categorized as follows: "Mainland China", "Taiwan", "Hong Kong", "Singapore", "Japan", "Rest of Asia", "United Kingdom", "Rest of Europe", "United States", "Canada", "Australia", "Other".

- **date_posted:** This must be the job posting date; do not extract the deadline (format should be: year-month-day; if the posting date is a few days or months ago, the format should be: a few days ago or a few months ago). If not found, mark it as "unposted"..

- **posting_url:** Please strictly use the provided URL: {url}

- **description:** 'description' is usually a general description of the company or department.

- **job_description:** A complete and detailed description of the job responsibilities, duties, and roles.

- **required_skills**: Mandatory qualifications, technical skills, certifications, or experience level required.

- **preferred_skills**: Bonus points, key skills, or preferred software/tools.

- **salary_range**: Salary, hourly rate, or pay range. Currency must be included (e.g., "$100k - $150k", "¥20k-30k").

- **benefits**: Company benefits, health insurance, 401k retirement plan, vacation policy, gym membership, etc. If not found, set it to "Unpublished".

- **open_closed**: Current job status. The default is "open" unless the text explicitly states that the job is "closed," "filled," or "expired."

    Input URL: {url}
    Input Webpage Text:
    ---
    {html_content}
    ---

    Output must be a valid JSON object matching this structure:
    {{
        "job_id": "string",
        "job_title": "string",
        "location": "string",
        "area": "string",
        "date_posted": "string",
        "posting_url": "{url}",
        "description": "string",
        "job_description": "string",
        "required_skills": "string",
        "preferred_skills": "string",
        "pay_range": "string",
        "benefits": "string",
        "open_closed": "string"
    }}
    """
    os.environ["http_proxy"] = "http://127.0.0.1:7890"
    os.environ["https_proxy"] = "http://127.0.0.1:7890"
    max_retries = 2
    # 3. 第三步：调用Gemini API
    print("📡 正在调用Gemini API提取信息...")
    http_options = {'timeout': 10000.0}
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=JobInfo,
                    temperature=0.1,
                    http_options=http_options
                )
            )
            # 将模型返回的JSON字符串解析为字典
            # print(response.text)
            return json.loads(response.text)
        except Exception as e:
            # 捕获错误
            print(f"⚠️ 第 {attempt + 1} 次尝试失败，错误详情：{e}")
            if attempt < max_retries - 1:
                print("⏳ 等待 2 秒后重试...")
                time.sleep(2)  # 等待几秒再重试
            else:
                print("❌ 达到最大重试次数，调用彻底失败。")
                return None


# ================= 主程序 =================
def get_job_information(company_name, urls):
    all_result = []
    fail_jobs = []
    index = 0
    for url in urls:
        print(f"正在处理: {url}...")

        # 1. 抓取网页内容
        page_text = fetch_url_content_rendered(url)
        if not page_text:
            print(f"无法获取网页内容: {url}")
            fail_jobs.append(url)
            continue

        # 2. 调用 Gemini
        try:
            result = analyze_job_with_gemini(url, page_text)
            index += 1
            print(f"成功提取: {result.get('job_title')}, 进度{index} / {len(urls)}")
            # 测试代码段
            # if result:
            #     formatted_json = json.dumps(result, indent=4, ensure_ascii=False)
            #     print("\n✅ 提取结果（JSON格式）:")
            #     print(formatted_json)
            #     return
            all_result.append(result)
        except Exception as e:
            print(f"处理失败 {url}: {e}")
            fail_jobs.append(url)
    fail_jobs_path = os.path.join('fail_jobs_url', f'fail_jobs_url_{company_name}.txt')
    # 将提取失败的url存储起来
    with open(fail_jobs_path, 'w', encoding='utf-8') as f:
        for link in fail_jobs:
            f.write(link + '\n')  # 每个链接占一行
    # 3. 导出到Excel
    if not all_result:
        print("❌ 无有效职位信息，跳过Excel导出")
        return
    # 转换为DataFrame（方便写入Excel）
    df = pd.DataFrame(all_result)
    # 数据清洗，确保获取的职位信息能够写入Excel
    df = clean_illegal_chars(df)
    # 调整列顺序
    columns = ["job_id", "job_title", "location", "area", "date_posted", "posting_url", "description",
               "job_description", "required_skills", "preferred_skills", "pay_range", "benefits", "open_closed"]
    df = df.reindex(columns=columns, fill_value=None)

    # 写入Excel（支持xlsx格式）
    now = datetime.now()
    month_day = now.strftime('%m%d')
    excel_path = os.path.join('jobs', f'jobs_{company_name}_scientist_{month_day}.xlsx')
    # 尝试读取已有数据，如果文件不存在则返回空DataFrame
    try:
        existing_df = pd.read_excel(excel_path, engine='openpyxl')
    except FileNotFoundError:
        existing_df = pd.DataFrame()
    # 合并新旧数据
    combined_df = pd.concat([existing_df, df], ignore_index=True)
    combined_df.to_excel(excel_path, index=False, engine="openpyxl")
    # ！！！注意⚠️：处理未爬取成功的职位内容请注释下面这行代码，并把上面注释的代码释放出来！！！
    # df.to_excel(excel_path, index=False, engine="openpyxl")
    print(f"🎉 导出完成！共{len(df)}条职位信息，文件路径：{excel_path}")

# 定义清洗函数：移除除 \t, \n, \r 以外的所有控制字符
def clean_illegal_chars(text):
    if isinstance(text, str):
        # 移除 ASCII 控制字符（0x00-0x08, 0x0B, 0x0C, 0x0E-0x1F, 0x7F）
        # 但保留 \t (0x09), \n (0x0A), \r (0x0D)
        text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
        # 也可以根据需要移除其他无法显示的 Unicode 字符
    return text


if __name__ == "__main__":
    # 在这里输入你的职位详情 URL 列表
    all_jobs_url = []
    #！！！注意⚠️：不同公司需要修改！！！
    company_name = "Medtronic"
    # ！！！注意⚠️：处理未爬取成功的职位内容请注释下面这行代码，并把下面第二行代码注释出来！！！
    # file_path = os.path.join('jobs_url', f'{company_name}_jobs.txt')
    file_path = os.path.join('fail_jobs_url', f'fail_jobs_url_{company_name}.txt')
    with open(file_path, 'r', encoding='utf-8') as file:  # 替换为你的文件路径
        for line in file:
            line = line.strip()  # 去除行尾的换行符和首尾空白
            if line:  # 跳过空行
                all_jobs_url.append(line)
    get_job_information(company_name, all_jobs_url)
