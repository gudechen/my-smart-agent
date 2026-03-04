import os
import streamlit as st
import json
import pandas as pd
from litellm import completion
from tavily import TavilyClient  # 【新增】Tavily 官方库
from datetime import datetime  # 【新增】导入Python的时间处理库

# 1. 密钥与环境配置
os.environ["OPENAI_API_KEY"] = st.secrets["DASHSCOPE_API_KEY"]
os.environ["OPENAI_API_BASE"] = "https://dashscope.aliyuncs.com/compatible-mode/v1"

# 🚀 初始化 Tavily 客户端
tavily_client = TavilyClient(api_key=st.secrets["TAVILY_API_KEY"])

st.title("🤖 满血版 Agent：会看表 + Tavily 军用级搜索")
#定义当前日期
current_date = datetime.now().strftime("%Y年%m月%d日")
# ==========================================
# 🌍 【核心升级】Tavily 专为 AI 设计的搜索工具
# ==========================================
def search_internet(query):
    """使用 Tavily 搜索引擎"""
    st.toast(f"🌍 局长正在调用 Tavily 搜索：【{query}】", icon="🌐")

    try:
        # 调用 Tavily API，max_results=3 限制条数避免大模型看晕
        response = tavily_client.search(query=query, max_results=3)

        # Tavily 返回的数据结构很清晰，提取其中的 results 列表
        results = response.get("results", [])

        if not results:
            return "【联网搜索结果】：未找到相关最新信息。"

        # 拼装给大模型看的高质量内容
        formatted_results = "【以下是 Tavily 引擎抓取的全网最新高价值信息】：\n"
        for i, res in enumerate(results):
            title = res.get('title', '无标题')
            content = res.get('content', '无内容')  # Tavily 会自动清洗并提炼核心内容
            formatted_results += f"{i + 1}. 标题：{title}\n   核心内容：{content}\n\n"

        return formatted_results

    except Exception as e:
        return f"【联网搜索报错】：搜索暂时失败，原因 {e}"


# ==========================================
tools_config = [{
    "type": "function",
    "function": {
        "name": "search_internet",
        "description": "当内部数据出现异常下跌，需要查询现实世界的新闻、竞争对手动态时，必须使用此工具获取外部情报",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "要搜索的关键词，例如'竞争对手最新动态'"}
            },
            "required": ["query"]
        }
    }
}]
# ==========================================

# ---------------------------------------------------------
# 📥 【新增模块】：文件上传区域
# ---------------------------------------------------------
st.markdown("### 1. 请把今日的数据报表丢给我吧！")
uploaded_file = st.file_uploader("支持 CSV 或 Excel 格式", type=["csv", "xlsx"])


if uploaded_file is not None:
    # 只要用户上传了文件，我们就用 Pandas 读取它
    try:
        if uploaded_file.name.endswith('.csv'):
            df = pd.read_csv(uploaded_file)
        else:
            df = pd.read_excel(uploaded_file)

        st.success("✅ 文件读取成功！")

        # 1. 展示原始表格
        st.write("📊 **数据预览：**")
        st.dataframe(df)

        # ==========================================
        # 🎨 【新增】大厂级 UI：自动生成精美交互式图表！
        # ==========================================
        st.write("📈 **业务趋势可视化：**")
        try:
            # 业务报表第一列通常是“日期”或“产品名”，我们把它设为横坐标 (X轴)
            chart_data = df.set_index(df.columns[0])
            # Streamlit 魔法：一键生成动态柱状图
            st.bar_chart(chart_data)
        except Exception as e:
            st.warning("⚠️ 表格格式较特殊，暂时无法画图，但不影响大模型分析。")
        # ==========================================

        # 2. 把表格转换成大模型能懂的文本格式（CSV字符串）
        data_string = df.to_csv(index=False)

        st.markdown("---")

        # 只有在上传了文件后，才显示“启动”按钮
        if st.button("🚀 启动全自动分析流水线"):

            # ---------------------------------------------------------
            # 第一环：Agent 1（数据局长）+ 工具使用
            # ---------------------------------------------------------

            with st.spinner("🕵️ 数据局长正在阅读表格，并思考是否需要调用外部工具..."):


                messages = [
                    {"role": "system",
                     "content": f"你是数据分析局长。当前真实日期是：{current_date}。你需要看一眼数据，判断是否有异常。如果异常需要外部信息，请调用 search_internet 工具。"},
                    # 把转换好的表格文本喂给 AI
                    {"role": "user", "content": f"请分析以下今日业务数据表格：\n{data_string}"}
                ]

                response_1 = completion(
                    model="openai/qwen-plus",
                    messages=messages,
                    tools=tools_config,
                    timeout=60
                )

                response_message = response_1.choices[0].message

                if response_message.tool_calls:
                    tool_call = response_message.tool_calls[0]
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)

                    st.warning(
                        f"🧠 **局长发现异常**：决定使用工具 `{function_name}`，搜索关键词：`{function_args['query']}`")

                    if function_name == "search_internet":
                        tool_result = search_internet(function_args["query"])
                        st.success(f"🌐 **工具返回的情报**：{tool_result}")

                        messages.append(response_message)
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": function_name,
                            "content": tool_result
                        })

                        response_2 = completion(
                            model="openai/qwen-plus",
                            messages=messages,
                            timeout=60
                        )
                        director_analysis = response_2.choices[0].message.content
                else:
                    director_analysis = response_message.content

                with st.expander("👀 点击查看【局长结合外部情报的内部分析草稿】"):
                    st.write(director_analysis)

            # ---------------------------------------------------------
            # 第二环：Agent 2（首席秘书）接手工作
            # ---------------------------------------------------------
            with st.spinner("👩‍💼 首席秘书正在润色邮件..."):
                secretary_prompt = f"""请把这份报告草稿改写为致总裁“王老板”的邮件。
                当前真实日期是：{current_date}。要求如实反映危机（包含外部竞争对手的情况），并提出安抚对策。
                【局长草稿】：{director_analysis}"""

                response_3 = completion(
                    model="openai/qwen-plus",
                    messages=[{"role": "user", "content": secretary_prompt}],
                    timeout=60
                )
                final_email = response_3.choices[0].message.content

                st.markdown("### ✉️ 最终提交给老板的邮件：")
                st.info(final_email)
                st.balloons()

    except Exception as e:
        st.error(f"❌ 读取文件时发生错误：{e}")
