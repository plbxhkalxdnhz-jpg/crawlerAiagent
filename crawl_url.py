import asyncio
import re
from playwright.async_api import async_playwright
from google import genai
from google.genai import types

# 正确的全局配置方式：初始化 Client
client = genai.Client(
    api_key="xxxxxxxxxxxxxx"
)

async def fetch_job_regex(url_list: list) -> dict:
    """
    异步调用 Gemini 提取单个网站的职位详情页前缀/正则
    """
    # 拼接URL列表为一个字符串，用换行符分隔
    urls_str = "\n".join(url_list)
    prompt = f"""You are an expert web scraper and data engineer. 
I will provide you with a list of URLs extracted from a company's career website. 

Your task is to analyze these URLs and generate a Regular Expression (Regex) that matches ONLY the URLs of **individual job detail pages** (pages that display a specific job description, job ID, and an "Apply" button).

Rules for analysis:
1. DO MATCH URLs that typically contain job titles, job req IDs, or numeric/alphanumeric identifiers.
2. DO NOT MATCH search pages, pagination pages (e.g., ?page=2, ?filter=), or generic /jobs/ index pages.
3. DO NOT MATCH privacy policies, terms of use, cookie policies, or accessibility pages.
4. DO NOT MATCH social media links (LinkedIn, Twitter, Facebook) or generic corporate domains.

Output Requirements:
- Return ONLY the raw Regex string. 
- For any job title, expressions containing "|" or multiple prefixes are prohibited. Only a single, simplified, standard URL must be output.
- Do NOT wrap the output in markdown blocks (like ```regex ... ```).
- Do NOT provide any explanations, greetings, or additional text.
- The Regex should be Python-compatible.

Here is the list of URLs to analyze:{urls_str}
"""

    try:
        # 异步调用 Gemini API
        response = await client.aio.models.generate_content(
            model="gemini-2.5-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(
                # response_mime_type="application/json",
                temperature=0.1,
            )
        )
        # 清理模型可能返回的 Markdown 标记 (尽管 prompt 里要求了不加，但做个兜底)
        raw_result = response.text.strip()
        clean_regex = re.sub(r'^```(regex)?|```$', '', raw_result).strip()
        return {
            "regex": clean_regex
        }

    except Exception as e:
        print(f"前缀表达式生成失败：{e}")
        return {
            "regex": "",
            "error": str(e)
        }

async def scrape_company_jobs(company_name, start_url):
    all_jobs = set()
    if company_name == "Moderna":
        regex_job_url = re.compile(r'https://modernatx\.wd1\.myworkdayjobs\.com/en-US/M_tx/job/.+_R\d+(?:-\d+)?')
    elif company_name == "Elanco Animal Health":
        regex_job_url = re.compile(r'https:\/\/elanco\.wd5\.myworkdayjobs\.com\/en-US\/External_Career\/job\/.*_R[0-9]+(-[0-9]+)?')
    elif company_name == "WSP Global Inc":
        regex_job_url = re.compile(r'https://emit\.fa\.ca3\.oraclecloud\.com/hcmUI/CandidateExperience/en/sites/CX_2001/requisitions/preview/[A-Z0-9_-]+')
    else: regex_job_url = ""
    async with async_playwright() as p:
        # browser = await p.chromium.launch(headless=False)  # 设为 False 可以看实时抓取过程
        # 使用持久化用户数据目录，路径可以自定义
        user_data_dir = f"./chrome/user_data_{company_name}"  # 建议按公司名隔离，也可统一用一个目录
        browser = await p.chromium.launch_persistent_context(
            user_data_dir,
            headless=False,  # 设为 False 可以看到实时操作
            args=['--disable-blink-features=AutomationControlled'],  # 可选，减少被检测的风险
            proxy={
                "server": "http://127.0.0.1:7890"  # 换成你自己的本地代理端口
            }
        )
        page = await browser.new_page()
        print(f"[{company_name}] 正在访问: {start_url}")
        await page.goto(start_url, wait_until="domcontentloaded", timeout=60000)
        # 针对于Archer Daniels Midland（ADM）网站
        if company_name == "Archer Daniels Midland（ADM）":
            search_input = page.locator('input[name="keyWordSearch"]')
            # 2. 等待这个可见的搜索框加载出来
            await search_input.wait_for()
            # 3. 【关键修复】你刚才的代码里不小心把输入内容的这一行删了，必须得先输入词！
            await search_input.fill("scientist")
            # 4. 触发搜索（直接针对该输入框模拟按下回车键）
            await search_input.press("Enter")
            # 5. 等待页面上的职位列表“更新”完成
            await page.wait_for_load_state("networkidle")
            await page.wait_for_timeout(20000)  # 稍微等待DOM渲染
        # 针对于Lonza Group网站
        if company_name == "Lonza Group":
            search_input = page.locator('#headerSearchQuery')
            # 2. 等待这个可见的搜索框加载出来
            await search_input.wait_for()
            # 3. 【关键修复】你刚才的代码里不小心把输入内容的这一行删了，必须得先输入词！
            await search_input.fill("scientist")
            # 4. 触发搜索（直接针对该输入框模拟按下回车键）
            await search_input.press("Enter")
            # 5. 等待页面上的职位列表“更新”完成
            await page.wait_for_load_state("networkidle")
            await page.wait_for_timeout(20000)  # 稍微等待DOM渲染
        # 针对于amgen网站
        if company_name == "amgen":
            await page.click('.pagination-view-more')
            await page.wait_for_timeout(2000)
        # 针对于gilead_sciences网站
        if company_name == "gilead_sciences":
            # 1. 使用带有 :visible 的选择器，Playwright 会自动帮你过滤出真正在屏幕上可见的那个搜索框
            search_input = page.locator('input[placeholder="Search by Keyword"]:visible')
            # 2. 等待这个可见的搜索框加载出来
            await search_input.wait_for()
            # 3. 【关键修复】你刚才的代码里不小心把输入内容的这一行删了，必须得先输入词！
            await search_input.fill("scientist")
            # 4. 触发搜索（直接针对该输入框模拟按下回车键）
            await search_input.press("Enter")
            # 5. 等待页面上的职位列表“更新”完成
            await page.wait_for_load_state("networkidle")
            await page.wait_for_timeout(20000)  # 稍微等待DOM渲染
        next_selector = '#next-page' #！！！⚠️：不同公司需要修改！！！
        # 2. 开始循环提取和翻页
        page_num = 1
        job_num = 0
        while True:
            print(f"[{company_name}] 正在提取第 {page_num} 页...")
            # 等待职位列表加载（如果页面是滚动加载，可以加一段向下滚动的JS）
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(2000)  # 稍微等待DOM渲染
            # 提取当前页的所有链接
            if company_name == "boehringer_ingelheim":
                target_selector = 'bi-advanced-search-result .results a'
                try:
                    # 2. 等待内容加载（改用通用选择器）
                    await page.wait_for_selector(target_selector, state='visible', timeout=15000)
                    # 3. 直接利用 Playwright 的自动穿透能力提取
                    # 注意：这里我们提取所有 a 标签的 href
                    hrefs = await page.locator(target_selector).evaluate_all(
                        '(elements) => elements.map(a => a.href)'
                    )
                except Exception as e:
                    print(f"提取失败: {e}")
                    # 如果还是不行，至少我们还有调试信息
            elif company_name == "gilead_sciences":
                await page.wait_for_timeout(20000)
                hrefs = await page.evaluate("""
                                            Array.from(
                                                document.querySelectorAll('.search-results__item a[href*="job"]')
                                            ).map(a => a.href)
                                            """)
            elif company_name == "WSP Global Inc":
                # 1. 先等待容器出现，确保内容已经加载
                await page.wait_for_selector('#jobscontainer')
                # 2. 然后再执行提取
                hrefs = await page.evaluate(
                    "Array.from(document.querySelectorAll('#jobscontainer a')).map(a => a.href)")
                print(f"链接已提取完！！！")
            elif "AECOM" in company_name.upper():
                # 检查下一页按钮是否存在且可用
                next_btn = page.locator(next_selector).last
                clicks = 1
                while True:
                    try:
                        # 等待按钮可见（最多等待10秒，可根据需要调整）
                        await next_btn.wait_for(state="visible", timeout=10000)
                        await next_btn.click()
                        print(f"点击成功！！！,第 {clicks} 次点击")
                        clicks += 1
                        await page.wait_for_load_state("domcontentloaded")
                        await page.wait_for_timeout(2000)
                        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        await page.wait_for_timeout(2000)
                    except Exception as e:
                        # 按钮不可见或超时，退出循环
                        print(f"按钮不可见或出错: {e}")
                        # 1. 修正 ID 为 'jobs' (根据图片显示)
                        await page.wait_for_selector('#jobs')
                        # 2. 提取容器内所有 <a> 标签的 href 属性
                        # 推荐写法：使用 Playwright 的 evaluate_all，更简洁
                        hrefs = await page.locator('#jobs a').evaluate_all("elements => elements.map(el => el.href)")
                        print(f"提取到 {len(hrefs)} 个链接")
                        await save_results(company_name, hrefs)
                        break
                return list(hrefs)
            else:
                hrefs = await page.evaluate("Array.from(document.querySelectorAll('a')).map(a => a.href)")
                print("链接已提取完！！！")
            if regex_job_url == "":
                rule = await fetch_job_regex(hrefs)
                regex_job_url = re.compile(rule['regex'])
                print(regex_job_url)
            if company_name == "WSP Global Inc":
                new_jobs = hrefs
            else:
                # 根据正则过滤职位链接
                new_jobs = [href for href in hrefs if regex_job_url.search(href)]
            if page_num == 1:
                job_num = len(new_jobs)
            before_count = len(all_jobs)
            all_jobs.update(new_jobs)
            after_count = len(all_jobs)

            print(f"[{company_name}] 第 {page_num} 页提取到 {after_count - before_count} 个新职位。")
            # 如果没有抓到新职位，可能到底了
            if after_count == before_count:
                print(f"[{company_name}] 没有发现新职位，结束翻页^_^")
                break
            if len(new_jobs) < job_num:
                print(f"[{company_name}] 职位已提取完，结束翻页^_^")
                break
            if company_name == "abbVie":
                page_num += 1
                # 1. 动态生成当前页的 URL
                current_url = start_url.replace("page=1", f"page={page_num}")
                print(current_url)
                # 2. 直接让 Playwright 跳转到修改后的新 URL
                await page.goto(current_url, wait_until="domcontentloaded", timeout=30000)
                continue
            # 3. 尝试点击下一页
            if not next_selector:
                break  # 如果没有下一页选择器，可能是单页或无限滚动（需特殊处理）
            try:
                # 检查下一页按钮是否存在且可用
                next_btn = page.locator(next_selector).last
                if await next_btn.is_visible() and await next_btn.is_enabled():
                    await next_btn.click()
                    print("点击成功！！！")
                    await page.wait_for_load_state("domcontentloaded")
                    await page.wait_for_timeout(2000)  # 缓冲时间，防止防爬阻截
                    if company_name == "WSP Global Inc":
                        # 1. 尝试等待加载动画显示 (限时较短，比如 3 秒)
                        # 原因是：如果网络极快，动画可能还没来得及显示就消失了，我们不希望程序在这里卡死
                        try:
                            await page.wait_for_selector("#spinner-animation-wrapper", state="visible", timeout=3000)
                            print("检测到加载动画...")
                        except:
                            # 如果 3 秒内没出现，可能是网络太快或者已经加载完了，直接跳过
                            print("未检测到动画或加载极快，继续下一步...")
                        # 2. 确保加载动画彻底消失 (这是最关键的一步)
                        # 只要这个元素变成了 display: none，说明数据已经填入页面
                        await page.wait_for_selector("#spinner-animation-wrapper", state="hidden", timeout=60000)
                        print("加载动画已消失，开始提取数据。")

                        # 3. 保险起见：再额外等待一下职位列表容器本身
                        await page.wait_for_selector(".pressResultList", state="visible")
                    page_num += 1
                else:
                    print(f"[{company_name}] 下一页按钮不可用，抓取结束>_<")
                    break
            except Exception as e:
                print(f"[{company_name}] 翻页失败或已到最后一页>_<: {e}")
                break

        await browser.close()
        await save_results(company_name, all_jobs)
        print(f"[{company_name}] 抓取完成！共获取 {len(all_jobs)} 个职位URL。")
        return list(all_jobs)


from pathlib import Path


async def save_results(company_name, all_jobs):
    # 创建目录
    output_dir = Path("jobs_url")
    output_dir.mkdir(exist_ok=True)
    total_count = len(all_jobs)
    # 限制爬取数量，增加后续爬取职位内容的稳定性，判断是否超过 1000 条
    if total_count > 1000:
        chunk_size = 500
        # 使用 range 按 500 的步长循环
        for i in range(0, total_count, chunk_size):
            # 获取当前切片 (例如 0-500, 500-1000, 1000-1200)
            chunk = all_jobs[i: i + chunk_size]
            # 计算当前是第几次划分 (1, 2, 3...)
            part_num = (i // chunk_size) + 1
            file_path = output_dir / f"{company_name}_jobs_{part_num}.txt"
            with open(file_path, "w", encoding="utf-8") as f:
                for url in chunk:
                    f.write(url + "\n")
            print(f"已保存分段文件: {file_path}, 包含 {len(chunk)} 条数据")
    else:
        # 不足 1000 条，按原逻辑保存为一个文件
        file_path = output_dir / f"{company_name}_jobs.txt"
        with open(file_path, "w", encoding="utf-8") as f:
            for url in all_jobs:
                f.write(url + "\n")
        print(f"已保存完整文件: {file_path}, 包含 {len(all_jobs)} 条数据")

async def main():
    #！！！注意⚠️：这里一次只选1家公司爬取！！！
    companies = [
        # {"name": "pfizer", "url": "https://www.pfizer.com/about/careers/search-results?langcode=en&keywords=scientist&count=10&sort=latest"},
        # {"name": "roche", "url": "https://careers.roche.com/global/en/search-results?keywords=scientist"},
        # {"name": "astra_zeneca", "url": "https://careers.astrazeneca.com/search-jobs/scientist/7684/1?glat=29.57900047302246&glon=106.52999877929688"},
        # {"name": "merck", "url": "https://jobs.merck.com/us/en/search-results?keywords=scientist"},
        # {"name": "novartis", "url": "https://www.novartis.com/careers/career-search?search_api_fulltext=scientist&field_job_posted_date=All&op=%E6%8F%90%E4%BA%A4"},
        # {"name": "bristol_myers_squibb", "url": "https://jobs.bms.com/careers?domain=bms.com&query=scientist&start=0&pid=137477797153&sort_by=relevance"},
        # {"name": "eli", "url": "https://careers.lilly.com/us/en/search-results?keywords=scientist"},
        # {"name": "sanofi", "url": "https://jobs.sanofi.com/en/search-jobs/scientist/2649/1"},
        # {"name": "gsk", "url": "https://jobs.gsk.com/en-gb/jobs?keywords=scientist&page=1"},
        # {"name": "amgen", "url": "https://careers.amgen.com/en/search-jobs/scientist/87/1"}, # 需要点击“查看更多”才会有点击“下一页”的按钮
        # {"name": "takeda_pharmaceutical_company", "url": "https://jobs.takeda.com/search-jobs/scientist/1113/1?glat=1.35208&glon=103.82"},
        # {"name": "gilead_sciences", "url": "https://gilead.yello.co/job_boards/v42vD4vKxb3AkKvV93YsrQ"},
        # {"name": "viatris", "url": "https://viatris.wd5.myworkdayjobs.com/en-US/External?q=scientist"},
        # {"name": "merck_k", "url": "https://careers.merckgroup.com/global/en/search-results?m=3&keywords=scientist"},
        # {"name": "csl_limited", "url": "https://jobs.csl.com/en/jobs?filterrific%5Bsearch_by_title_and_description%5D=scientist&filterrific%5Bwith_location3%5D=&filterrific%5Bwith_location2%5D=&filterrific%5Bwith_location1%5D=&filterrific%5Bwith_multiple_companies%5D%5B%5D=&filterrific%5Bwith_mu"},
        # {"name": "Bayer", "url": "https://talent.bayer.com/careers?query=Scientist&pid=562949976043821&domain=bayer.com&sort_by=relevance&hl=en&triggerGoButton=false"}, # 瀑布，需要单独抓包
        # {"name": "Novo Nordisk", "url": "https://www.novonordisk.com/careers/find-a-job/career-search-results.html?searchText=&countries=&categories="}, # 瀑布，需要单独抓包
        # {"name": "boehringer_ingelheim", "url": "https://www.boehringer-ingelheim.com/careers/job-search?currentPage=1&pageSize=25&keyword=scientist"}, # 真实访客
        # {"name": "abbVie", "url": "https://careers.abbvie.com/en/jobs?q=scientist&options=&page=1&la=0&lo=0&lr=100"}, # 异步调用
        # {"name": "BeiGene", "url": "https://beigene.wd5.myworkdayjobs.com/en-US/BeiGene?q=scientist"},
        # {"name": "Zoetis", "url": "https://zoetis.wd5.myworkdayjobs.com/zoetis/jobs?q=scientist"},
        # {"name": "Elanco Animal Health", "url": "https://elanco.wd5.myworkdayjobs.com/External_Career?q=scientist"},
        # {"name": "Shanghai Fosun Pharmaceutical", "url": "https://fosunpharma.zhiye.com/social?k=%E7%A7%91%E5%AD%A6%E5%AE%B6&c=&p=&d=&PageIndex=1&class=1&n=%E5%85%A8%E9%83%A8&pn=%E5%85%A8%E9%83%A8"},
        # {"name": "BeiGene", "url": "https://app.mokahr.com/apply/beigene/98934?sourceToken=ac8c1724c2ec857aed0ae5d025631e2a#/jobs?keyword=scientist&page=1&anchorName=jobsList"},
        # {"name": "WuXi AppTec", "url": "https://wuxiapptec.zhiye.com/jobs#KeyWords=scientist"}, # 需要抓包
        {"name": "Medtronic", "url": "https://medtronic.wd1.myworkdayjobs.com/zh-CN/MedtronicCareers?q=scientist"},
        # {"name": "Stryker Corporation", "url": "https://careers.stryker.com/jobs?keyword=scientist"},
        # {"name": "Jacobs Solutions Inc", "url": "https://careers.jacobs.com/en_US/careers/SearchJobs/scientist?listFilterMode=1&jobRecordsPerPage=10&"},
        # {"name": "Arcadis NV", "url": "https://jobs.arcadis.com/careers?domain=arcadis.com&query=scientist&start=0&pid=563671529905171&sort_by=relevance"},
        # {"name": "Exxon Mobil Corp", "url": "https://jobs.exxonmobil.com/search/?createNewAlert=false&q=scientist&locationsearch=&optionsFacetsDD_department=&optionsFacetsDD_shifttype=&optionsFacetsDD_country="},
        # {"name": "Cargill Inc", "url": "https://careers.cargill.com/en/search-jobs/scientist/23251/1?glat=29.72616958618164&glon=106.79855346679688"},
        # {"name": "Thermo Fisher Scientific", "url": "https://jobs.thermofisher.com/global/en/search-results?m=3&keywords=scientist"},
        # {"name": "Salesforce Inc", "url": "https://careers.salesforce.com/en/jobs/?search=scientist&pagesize=20#results"},
        # {"name": "Abbott", "url": "https://www.jobs.abbott/us/en/search-results?keywords=scientist"},
        # {"name": "Corteva Agriscience", "url": "https://apply.corteva.com/careers?domain=corteva.com&query=scientist&start=0&pid=893394238694&sort_by=relevance"},
        # {"name": "Fresenius Kabi", "url": "https://karriere.fresenius.de/en-US/job-search?encodedParameters=7b226c616e6775616765223a22656e2d5553222c226c696d6974223a32302c226f6666736574223a302c22696e636c7564655f7465726d5f636f756e7473223a747275652c2274657874223a22736369656e74697374227d"},
        # {"name": "Agilent Technologies", "url": "https://agilent.wd5.myworkdayjobs.com/zh-CN/Agilent_Careers?q=scientist"},
        # {"name": "GE HealthCare", "url": "https://careers.gehealthcare.com/global/en/search-results?keywords=scientist"},
        # {"name": "United Health Group", "url": "https://careers.unitedhealthgroup.com/search-jobs/scientist/34088/1"},
        # {"name": "Reckitt Benckiser", "url": "https://careers.reckitt.com/search/?q=scientist"},
        # {"name": "Intuitive Surgical", "url": "https://careers.intuitive.com/en/jobs/?search=scientist&origin=global"},
        # {"name": "dsm-firmenich", "url": "https://jobs.dsm-firmenich.com/careers?query=scientist&start=0&pid=562949967896593&sort_by=relevance"},
        # {"name": "3M Co", "url": "https://3m.wd1.myworkdayjobs.com/en-US/Search?q=scientist"},
        # {"name": "Corning", "url": "https://corningjobs.corning.com/search/?createNewAlert=false&q=scientist&locationsearch=&optionsFacetsDD_city=&optionsFacetsDD_state=&optionsFacetsDD_country=&optionsFacetsDD_location=&optionsFacetsDD_facility=&optionsFacetsDD_department=&optionsFacetsDD_title="},
        # {"name": "WSP Global Inc", "url": "https://www.wsp.com/en-gl/careers/job-opportunities?query=scientist"},
        # {"name": "Bio-Techne", "url": "https://biotechne.wd5.myworkdayjobs.com/Biotechne?q=scientist"},
        # {"name": "Oxford Nanopore Technologies", "url": "https://ejnh.fa.em2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/jobs?keyword=scientist&mode=location"},
        # {"name": "baijishenzhou", "url": "https://app.mokahr.com/apply/beigene/98934?sourceToken=ac8c1724c2ec857aed0ae5d025631e2a#/jobs?keyword=scientist"},
        # {"name": "Arrowhead Pharmaceuticals", "url": "https://arrowheadpharma.com/en-us/careers/job-openings/5100581007"},
        # {"name": "BioNTech", "url": "https://jobs.biontech.com/search/?createNewAlert=false&q=scientist&optionsFacetsDD_location=&optionsFacetsDD_customfield1=&optionsFacetsDD_customfield2="},
        # {"name": "Moderna", "url": "https://modernatx.wd1.myworkdayjobs.com/M_tx?q=scientist"},
        # {"name": "Danaher (Cepheid)", "url": "https://jobs.danaher.com/global/en/search-results?keywords=scientist"},
        # {"name": "Sartorius AG", "url": "https://www.sartorius.com/en/company/careers#list=38560&19822_38560=scientist"},
        # {"name": "AECOM_construction", "url": "https://aecom.jobs/career-area/construction/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_science", "url": "https://aecom.jobs/career-area/science/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_program-project-management", "url": "https://aecom.jobs/career-area/program-project-management/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_design", "url": "https://aecom.jobs/career-area/design/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_engineering", "url": "https://aecom.jobs/career-area/engineering/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_survey-estimation", "url": "https://aecom.jobs/career-area/survey-estimation/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_digital-engineering-technology", "url": "https://aecom.jobs/career-area/digital-engineering-technology/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_quality", "url": "https://aecom.jobs/career-area/quality/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_business-development", "url": "https://aecom.jobs/career-area/business-development/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_planning", "url": "https://aecom.jobs/career-area/planning/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_finance", "url": "https://aecom.jobs/career-area/finance/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_consulting_services", "url": "https://aecom.jobs/career-area/consulting-services/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_business_management", "url": "https://aecom.jobs/career-area/business-management/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_marketing_communications", "url": "https://aecom.jobs/career-area/marketing-communications/jobs/?q=scientist&r=25"},
        # {"name": "AECOM_safety_health_environment", "url": "https://aecom.jobs/career-area/safety-health-environment/jobs/?q=scientist&r=25"},
        # {"name": "Lonza Group", "url": "https://www.lonza.com/careers/job-search#search-results"},
        # {"name": "Archer Daniels Midland（ADM）", "url": "https://sjobs.brassring.com/TGnewUI/Search/Home/Home?partnerid=25416&siteid=5998#home"},
    ]

    # 控制并发量，建议设为 3-5，太快会被封IP
    semaphore = asyncio.Semaphore(3)

    async def bound_scrape(company):
        async with semaphore:
            await scrape_company_jobs(company["name"], company["url"])

    tasks = [bound_scrape(c) for c in companies]
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())