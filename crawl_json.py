from pathlib import Path


def scrape_load_more_api(api_url, base_params, headers, pagination_config, extract_jobs_func, extract_url_func):
    """
    处理带 "Load More" 机制的招聘网站通用抓取函数

    :param api_url: 抓包得到的后台 API 地址
    :param base_params: 基础请求参数字典 (如搜索词 query, domain 等)
    :param headers: 请求头 (通常需要 User-Agent 防反爬)
    :param pagination_config: 分页配置字典:
           - 'offset_key': 控制偏移量的参数名 (如 'start', 'offset', 'page')
           - 'limit_key': 控制每页数量的参数名 (如 'num', 'limit')
           - 'limit_value': 每次加载的条数 (如 10, 20)
           - 'type': 'offset'(按条数偏移，0,10,20) 或 'page'(按页码递增，1,2,3)
    :param extract_jobs_func: 解析响应体，返回职位列表的函数 (回调)
    :param extract_url_func: 从单个职位节点中提取详情 URL 的函数 (回调)
    """
    all_job_urls = set()

    # 初始化起始偏移量或页码
    current_offset = 1 if pagination_config['type'] == 'page' else 0
    limit_val = pagination_config['limit_value']

    while True:
        # 组装本次请求的参数
        params = base_params.copy()
        params[pagination_config['offset_key']] = current_offset
        params[pagination_config['limit_key']] = limit_val

        try:
            # 发送请求
            response = requests.get(api_url, params=params, headers=headers, timeout=10)
            response.raise_for_status()
            data = response.json()  # 解析 JSON 响应
        except Exception as e:
            print(f"请求出错或解析 JSON 失败, 跳出循环: {e}")
            break

        # 从 JSON 中提取当前批次的职位列表
        jobs = extract_jobs_func(data)

        # 核心停止条件：如果返回的列表为空，说明 "Load More" 已经到底了
        if not jobs or len(jobs) == 0:
            print("没有更多职位数据，抓取结束。")
            break

        # 遍历当前批次的职位，提取职位详情页的 URL
        before_count = len(all_job_urls)
        for job in jobs:
            url = extract_url_func(job)
            if url:
                all_job_urls.add(url)
        after_count = len(all_job_urls)
        if after_count - before_count > 0:
            print(f"成功获取本批次 {after_count - before_count} 个职位... 当前累计获取: {len(all_job_urls)} 个")
        else:
            break
        if len(jobs) < limit_val:
            print(f"本批次获取数量({len(jobs)})少于请求数量({limit_val})，真实数据已触底，停止抓取。")
            break
        # 更新分页参数，模拟点击了 "Load More"
        if pagination_config['type'] == 'page':
            current_offset += 1  # 页码模式: 1, 2, 3...
        else:
            current_offset += limit_val  # 偏移量模式: 0, 10, 20...

        # 礼貌性延迟，防止请求过快被服务器拦截
        time.sleep(1.5)

    return all_job_urls


def get_novo_job_url():
    # 1. 抓包拿到的 API 和 参数配置
    company_name = "novo"
    # 1. 抓包拿到的 API (假设抓到的后台搜索接口)
    api_url = "https://www.novonordisk.com/bin/nncorp/careersearch"

    # 2. 把原来 URL 里 ? 后面的内容，全部工整地放进 params 字典里
    # 注意：我这里帮你把长串的 URL 解码成了清晰的字典格式
    params = {
        "keyword": "scientist",
        "country": "Denmark;United States;China Mainland;Australia;Azerbaijan;Belgium;Brazil;Canada;Czech Republic;France;Germany;Hong Kong;Hungary;India;Indonesia;Israel;Japan;Luxembourg;Malaysia;Mexico;Netherlands;Pakistan;Panama;Poland;Romania;Saudi Arabia;South Africa;South Korea;Spain;Switzerland;Taiwan;Turkey;United Kingdom;Vietnam",
        "category": "Business Support & Administration;Clinical Development;Corporate Affairs;Data & AI;Digital & IT;Education;Engineering & Technical;Finance;Human Resource Management;Legal, Compliance & Audit;Manufacturing;Market Access;Procurement;Project Management & Agile;Quality;Reg Affairs & Safety Pharmacovigilance;Research;Supply Chain;Business Development & Strategy;Commercial Marketing;Medical Affairs;Sales",
        "locale": "en"
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",  # 确保返回的是JSON
        "Referer": "https://www.novonordisk.com/careers/find-a-job/career-search-results.html"  # 加上 Referer 防反爬
    }

    # 2. 分页配置: 假设它是通过 offset(偏移量) 和 limit(限制数量) 进行翻页的
    pagination = {
        'offset_key': 'offset',  # 实际抓包如果叫 'page'，就把这里改成 'page'
        'limit_key': 'limit',  # 如果没用到 limit 参数，可以在原函数中进行相应删减
        'limit_value': 10,
        'type': 'offset'
    }


    # 3. 编写如何从 JSON 提取列表的规则
    def get_jobs(data):
        # 拜耳的返回数据格式: {"positions":[ {...}, {...} ] }
        return data.get("data", []).get("jobs", [])


    # 4. 编写如何拼接详情页 URL 的规则
    def get_url(job):
        link = job.get("jobId")  # 假设 JSON 里有这个字段
        if link:
            # 如果是相对路径 (如 /careers/job-123.html)，需要拼接主域名
            return f"https://www.novonordisk.com/content/nncorp/global/en/careers/find-a-job/job-ad.{link}.html"
        return None


    # 执行抓取
    print(f"开始抓取 {company_name} 职位 URL...")
    job_urls = scrape_load_more_api(
        api_url, params, headers, pagination, get_jobs, get_url
    )
    print(f"{company_name}抓取完成，共获得 {len(job_urls)} 个详情页链接。")
    # 保存结果
    save_results(company_name, job_urls)

def get_bayer_job_url():
    company_name = "bayer"
    # 1. 抓包拿到的 API 和 参数配置
    api_url = "https://talent.bayer.com/api/apply/v2/jobs"
    params = {"domain": "bayer.com", "query": "Scientist"}
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36"
    }

    # 2. 分页配置: 拜耳使用的是 start 参数，每次取 10 条
    pagination = {
        'offset_key': 'start',
        'limit_key': 'num',
        'limit_value': 10,
        'type': 'offset'  # 0, 10, 20, 30...
    }

    # 3. 编写如何从 JSON 提取列表的规则
    def get_jobs(data):
        # 拜耳的返回数据格式: {"positions":[ {...}, {...} ] }
        return data.get("positions", [])

    # 4. 编写如何拼接详情页 URL 的规则
    def get_url(job):
        job_id = job.get("id")
        if job_id:
            return f"https://talent.bayer.com/careers/job/{job_id}"
        return None

    # 执行抓取
    print("开始抓取 Bayer 职位 URL...")
    job_urls = scrape_load_more_api(
        api_url, params, headers, pagination, get_jobs, get_url
    )
    print(f"Bayer 抓取完成，共获得 {len(job_urls)} 个详情页链接。")
    # 保存结果
    save_results(company_name, job_urls)

def get_boehringer_job_url():
    company_name = "boehringer_ingelheim"

    # 1. GraphQL API
    api_url = "https://searchui.search.windows.net/indexes/bi-prod/docs/search?api-version=2020-06-30"

    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0"
    }

    # 2. 分页配置（GraphQL 通常用 page / size）
    pagination = {
        "page_key": "currentPage",
        "size_key": "pageSize",
        "size_value": 25,
        "type": "page"   # 1,2,3...
    }

    # 3. GraphQL 查询模板
    def build_payload(page):
        return {
            "operationName": "JobSearch",
            "variables": {
                "keyword": "scientist",
                "currentPage": page,
                "pageSize": 25
            },
            "query": """
            query JobSearch($keyword: String, $currentPage: Int, $pageSize: Int) {
              jobSearch(
                keyword: $keyword
                currentPage: $currentPage
                pageSize: $pageSize
              ) {
                jobs {
                  id
                  title
                  url
                }
              }
            }
            """
        }

    # 4. 提取职位列表
    def get_jobs(data):
        try:
            return data["data"]["jobSearch"]["jobs"]
        except:
            return []

    # 5. 提取详情页 URL
    def get_url(job):
        return job.get("url")

    # 6. 分页抓取
    job_urls = []
    page = 1

    print("开始抓取 Boehringer 职位 URL...")

    while True:
        payload = build_payload(page)
        response = requests.post(api_url, json=payload, headers=headers)

        if response.status_code != 200:
            print("请求失败:", response.status_code)
            break

        data = response.json()
        jobs = get_jobs(data)

        if not jobs:
            break

        for job in jobs:
            url = get_url(job)
            if url:
                job_urls.append(url)

        print(f"第 {page} 页抓取完成，当前累计 {len(job_urls)} 条")

        page += 1

    print(f"Boehringer 抓取完成，共获得 {len(job_urls)} 个职位链接。")

    # 保存
    save_results(company_name, job_urls)

def save_results(company_name, job_urls):
    # 保存结果
    Path("jobs_url").mkdir(exist_ok=True)
    # 构建路径并写入文件
    file_path = Path("jobs_url") / f"{company_name}_jobs.txt"
    with open(file_path, "w", encoding="utf-8") as f:
        for url in job_urls:
            f.write(url + "\n")


import requests
import time

def get_bgi_job_urls(company_name, keyword):
    """
    获取华大基因招聘网站特定关键词下的职位URL
    """
    # 核心修正 1: 北森社招搜索的标准 API 路径
    api_url = "https://genomics.zhiye.com/api/Jobad/GetJobAdPageList"

    # 基础详情页URL
    base_detail_url = "https://genomics.zhiye.com/social/detail?jobAdId="

    headers = {
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json;charset=UTF-8",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": f"https://genomics.zhiye.com/jobs",
        "X-Requested-With": "XMLHttpRequest"
    }


    job_urls = []
    page_index = 0
    page_size = 20

    print(f"开始抓取关键词为 '{keyword}' 的职位...")

    while True:
        payload = {
            "KeyWords": keyword,
            "PageIndex": page_index,
            "PageSize": page_size,
        }

        try:
            # 发送请求
            response = requests.post(api_url, json=payload, headers=headers)

            # 解决 BOM 编码问题并解析 JSON
            response.encoding = 'utf-8-sig'
            data = response.json()
            # 2. 获取职位列表 (根据你提供的报文，Data 直接就是 List)
            job_list = data.get("Data", [])

            if not job_list:
                print("未发现更多职位，抓取结束。")
                break

            for job in job_list:
                # 注意：URL 里的 jobAdId 实际上对应 JSON 里的 'Id' (UUID 格式)
                uuid = job.get("Id")
                if uuid:
                    full_url = f"{base_detail_url}{uuid}"
                    job_urls.append(full_url)
            print(f"第 {page_index + 1} 页抓取完成，已获取 {len(job_urls)} 个职位信息")
            # 3. 翻页停止逻辑
            if len(job_list) < page_size:
                break

            page_index += 1
            time.sleep(1)  # 礼貌间歇

        except Exception as e:
            print(f"处理第 {page_index} 页时发生异常: {e}")
            break
    save_results(company_name, job_urls)

if __name__ == "__main__":
    # ！！！注意⚠️：每次运行只能爬取一家公司！！！
    # get_novo_job_url()
    # get_bayer_job_url()
    get_bgi_job_urls("BGI", "scientist")