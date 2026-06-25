from datetime import datetime
import time
from google import genai
import pandas as pd
import json
from google.genai import types
from pydantic import BaseModel
from pathlib import Path


# ================= 数据结构定义 =================
class RateInfo(BaseModel):
    job_id: str
    job_title: str
    job_description: str
    Bioinformatics_Sequence_Analysis: int
    Bioinformatics_Sequence_Analysis_Reasons: str
    Biology_Imaging_Techniques : int
    Biology_Imaging_Techniques_Reasons: str
    Biophysics_Single_Molecule_Techniques: int
    Biophysics_Single_Molecule_Techniques_Reasons: str
    Bioinstrumentation_Biosensors: int
    Bioinstrumentation_Biosensors_Reasons: str
    Biostatistics_Health_Data_Science: int
    Biostatistics_Health_Data_Science_Reasons: str
    cancer_biology: int
    cancer_biology_Reasons: str
    Cell_Biology_Signaling: int
    Cell_Biology_Signaling_Reasons: str
    Chemical_Biology: int
    Chemical_Biology_Reasons: str
    Cognitive_Neuroscience: int
    Cognitive_Neuroscience_Reasons: str
    Developmental_Stem_Cell_Biology: int
    Developmental_Stem_Cell_Biology_Reasons: str
    Ecology_Conservation_Biology: int
    Ecology_Conservation_Biology_Reasons: str
    Environmental_Toxicology: int
    Environmental_Toxicology_Reasons: str
    Enzymology_Metabolism: int
    Enzymology_Metabolism_Reasons: str
    Epidemiology_Chronic_Cancer: int
    Epidemiology_Chronic_Cancer_Reasons: str
    Epidemiology_Infectious_Diseases: int
    Epidemiology_Infectious_Diseases_Reasons: str
    Population_Evolutionary_Genetics : int
    Population_Evolutionary_Genetics_Reasons: str
    Genetic_Counseling: int
    Genetic_Counseling_Reasons: str
    Global_Health_Policy_Management: int
    Global_Health_Policy_Management_Reasons: str
    Health_Informatics: int
    Health_Informatics_Reasons: str
    Health_Economics_Outcomes_Research: int
    Health_Economics_Outcomes_Research_Reasons: str
    Immunology_immune_therapy: int
    Immunology_immune_therapy_Reasons: str
    Occupational_Industrial_Hygiene : int
    Occupational_Industrial_Hygiene_Reasons: str
    Marine_Aquatic_Biology: int
    Marine_Aquatic_Biology_Reasons: str
    Medical_Clinical_Genomics: int
    Medical_Clinical_Genomics_Reasons: str
    Microbial_Pathogenesis: int
    Microbial_Pathogenesis_Reasons: str
    Molecular_Genetics: int
    Molecular_Genetics_Reasons: str
    Neuroscience_Cognitive_Behavioral: int
    Neuroscience_Cognitive_Behavioral_Reasons: str
    Neuroscience_Cellular_Systems: int
    Neuroscience_Cellular_Systems_Reasons: str
    Pharmacology_Pharmaceutical_Sciences: int
    Pharmacology_Pharmaceutical_Sciences_Reasons: str
    Protein_Biochemistry: int
    Protein_Biochemistry_Reasons: str
    Structural_Biology: int
    Structural_Biology_Reasons: str
    Systems_Biology_Network_Modeling: int
    Systems_Biology_Network_Modeling_Reasons: str
    Virology: int
    Virology_Reasons: str
    Cell_Tissue_Biomaterials: int
    Cell_Tissue_Biomaterials_Reasons: str
    Computational_Medicine : int
    Computational_Medicine_Reasons: str
    Data_AI: int
    Data_AI_Reasons: str
    Global_Health: int
    Global_Health_Reasons: str
    Imaging_Devices: int
    Imaging_Devices_Reasons: str
    Immunoengineering: int
    Immunoengineering_Reasons: str
    Maternal_Child_Health: int
    Maternal_Child_Health_Reasons: str
    Neuroengineering: int
    Neuroengineering_Reasons: str
    Public_Health_Nutrition: int
    Public_Health_Nutrition_Reasons: str
    Social_Behavioral_Sciences: int
    Social_Behavioral_Sciences_Reasons: str
    Environmental_Epidemiology: int
    Environmental_Epidemiology_Reasons: str

# ================= 1. 配置区域 =================
# 正确的全局配置方式：在初始化 Client 时设置 http_options
client = genai.Client(
    api_key="xxxxxxxxxxx"
)

# ================= 2. 读取文件 =================
# 读取未打分职位（！！！注意⚠️：读取打分失败职位时，请注释该段代码！！！）
jobs_df = pd.read_excel(
    # 根据自己的爬取信息的位置而定，一般在jobs文件夹里
    '/Users/Zhuanz/Desktop/研究生学习/crawlerAiagent/jobs/jobs_Medtronic_scientist_0624.xlsx',
    sheet_name='Sheet1'
)
# 读取打分失败职位（！！！注意⚠️：读取未打分职位时，请注释该段代码！！！）
# now = datetime.now()
# month_day = now.strftime('%m%d')
# jobs_df = pd.read_excel(f'rate_data/rate_fail_jobs_{month_day}.xlsx')
# 打分维度
with open('rate_data/cluster20260427.txt', 'r', encoding='utf-8') as f:
    clusters = f.read()      # 将整个文件读成一个字符串
# 读取案例（暂无）
# with pdfplumber.open('rate_data/one example.pdf') as pdf:
#     examples_info = ""
#     for page in pdf.pages:
#         examples_info += page.extract_text()


# ================= 3. 定义 Prompt 模板 =================
def build_prompt(job):
    prompt = f"""
你是一个生命科学领域的资深面试官。请客观评估该职位与所给映射领域的匹配度。
请注意：你的评估逻辑必须严格向一套已有的标准参考系统（Revised 基准）对齐。
【当前职位】
Job Title: {job.get('job_title')}
Job Description:
{job.get('job_description')}

【严格向 Revised 对齐的打分红线（宁高勿低原则）】
请严格遵守以下打分边界。参考系统（Revised 基准）在判定相关性时非常宽泛和包容，你的打分【只能比平时主观判断更高（一般高一个等级，比如1-4判断至5-7），绝对允许适度溢价，但严禁打低】：

- 0 分：绝对不允许出现 0 分。所有未提及或不相关的背景，一律保底打 1 分。
- 1 分（底层保底分）：仅用于职位描述中完全没有出现任何相关概念的绝对不相关领域。
- 2-4 分（弱相关）：岗位不以该领域为核心，但有间接涉及。
- 5-7 分（中度相关 - 重点拦截区）：
  * 请注意：只要该岗位属于高级科学家（如 Principal Scientist）、总监（Director）或者特定领域的专家（如 Product Specialist），即使 JD 中没有写明硬性代码或实验要求，只要该领域属于其【默认应该具备的宏观行业背景、数据素养或上下游交叉业务】，请立刻慷慨地给出 5-7 分！
  * 严禁将这类具有潜在宏观联系的领域打到 1-4 分去。宁可高估，绝不低估。
  * 注意：若打此分数段，必须在 reason 中明确说明候选人补齐什么技能后可提升至 8+ 分。
- 8-9 分（强相关）：完全符合岗位的绝大部分硬性核心指标。如果大模型你认为该岗位有 5-7 分的潜力，且它又是岗位的核心关键词，允许直接拔高打到 8-9 分。
- 10 分（极少出现）：仅用于该岗位的官方名称与该领域完全一致的教科书级情况。

【额外对齐校准提示】
- 只要岗位涉及商业、市场或产品专家，其与“Global Health（全球健康）”、“Health Economics（健康经济学）”等宏观管理领域的匹配度【至少为 5 分】。
- 只要岗位属于高级研发科学家（Principal Scientist 及以上），其与基础干实验领域（如 Data & AI, Biostatistics）的匹配度【至少为 5 分】。

【目标领域清单】
{clusters}

请收起严格控分的习惯。请换位思考，克隆 Revised 基准极具包容性、宁高勿低的打分风格，直接进行打分并填充入对应的 JSON Schema 中。

【输出要求】
请务必仅输出纯 JSON 格式的数据，不要输出任何 Markdown 标记（如 ```json）或其他解释性文字。打分原因reason请用中文。
"""
    return prompt


# ================= 4. 调用 API 并处理结果 =================
def score_job(job_description):
    prompt = build_prompt(job_description)
    print("📡 正在调用Gemini API给职位打分～～")
    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=RateInfo,
                    temperature=0.1,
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
    return None


# ================= 5. 循环执行并保存结果 =================
if __name__ == "__main__":
    results = []
    rate_fail_jobs = []
    # ！！！注意⚠️：不同公司需要修改！！！
    company_name = 'Medtronic'
    # company_name = 'sheet1'
    for index, row in jobs_df.iterrows():
        print(f"正在处理第 {index + 1}/{len(jobs_df)} 个职位...")
        job = row.to_dict()
        score_result = score_job(job)
        if score_result is not None:
            score_result['job_id'] = job.get("job_id")
            score_result['job_title'] = job.get("job_title")
            score_result['job_description'] = job.get("job_description")
            results.append(score_result)
        else:
            rate_fail_jobs.append(job)
        # 格式化打印，每个键值对一行，缩进2个空格
        # print(json.dumps(score_result, indent=2, ensure_ascii=False))
        # print("-" * 50)  # 可选的分隔线
        # break
    # 保存为新的表格（需要你自己命名）
    output_df = pd.DataFrame(results)
    base_dir = Path(__file__).resolve().parent
    # ！！！注意⚠️：修改为当前打分的公司名！！！
    file_path = base_dir / "rate_data" / "Medtronic.xlsx"
    # 确保 rate_data 文件夹存在
    file_path.parent.mkdir(parents=True, exist_ok=True)
    # 如果文件存在就追加，不存在就新建
    if file_path.exists():
        with pd.ExcelWriter(
                file_path,
                engine='openpyxl',
                mode='a',
                if_sheet_exists='replace'
        ) as writer:
            output_df.to_excel(
                writer,
                sheet_name=company_name,
                index=False
            )
    else:
        with pd.ExcelWriter(
                file_path,
                engine='openpyxl',
                mode='w'
        ) as writer:
            output_df.to_excel(
                writer,
                sheet_name=company_name,
                index=False
            )
    failed_jobs_df = pd.DataFrame(rate_fail_jobs)
    now = datetime.now()
    month_day = now.strftime('%m%d')
    # 打分失败的结果在这，你需要及时进行重新打分
    failed_jobs_df.to_excel(f'rate_data/rate_fail_jobs_{month_day}.xlsx', index=False, engine="openpyxl")
    print("打分完成，结果已保存！")