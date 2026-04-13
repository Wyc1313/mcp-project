# -*- coding: utf-8 -*-
import os
import sys
import asyncio
import json
from openai import OpenAI
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# ==================== 配置区 ====================
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "sk-4888ffa91a2e4c3c812fadd9be21d500")
BASE_URL = "https://api.deepseek.com/v1"
MODEL = "deepseek-chat"
MCP_SERVER_SCRIPT = r"C:\Users\wyc\mcp_server.py"   # 请确认路径正确

TEXT_CONTENT = """
在国内，智能生产线故障识别技术取得了显著的突破，主要集中在设备状态监测、故障预测 与诊断系统的开发上。随着工业自动化和信息化水平的提高，越来越多的研究开始关注如何通过 先进的算法和技术手段实现生产线的故障早期预警与自动诊断。例如，某些研究者对实验产线设 备的故障机理进行了深入分析，提出了一种基于长短时记忆网络（LSTM）与双重LSTM（Dual LSTM）混合模型的方案。这种方法在传统LSTM网络的基础上，针对“误差累积”问题进行改进， 从而提升了预测精度与鲁棒性。该模型在处理设备状态变化时，不仅能够实现高效的故障预测， 还能为生产线管理者提供实时的故障预警信息，从而显著降低了故障发生的概率，并提高了生产 的稳定性与安全性。特别是在高风险设备或复杂工艺中，该方法表现出了较强的应用潜力。同时，支持向量机（SVM）作为一种经典的机器学习方法，仍然广泛应用于生产线的故障诊 断任务中。为了克服SVM在高维数据和非线性问题中的局限性，国内研究者通过引入粒子群算法 （PSO）对SVM的参数进行优化，进一步提升了诊断系统的准确性与鲁棒性。例如，某些研究基 于Qt平台开发了火控系统故障预测模型，该模型能够实时监控设备状态并在故障发生之前发出预 警，从而提前采取措施避免生产线停机。该系统的实时性和高效性有效保障了生产线的安全与效 率，为国内智能制造领域的应用提供了宝贵的经验。在国外，生产线故障识别领域的研究也取得了显著进展，尤其是在机器学习、深度学习和数据融合技术的应用上。随着工业4.0时代的到来，越来越多的生产线开始利用智能控制系统和大数 据分析进行故障预警与优化管理。国外研究者提出了基于自适应控制图限值的故障检测方法，该 方法结合了S控制图和历史数据的95%与99%分位数作为上限，能有效应对低方差过程的特点。该方法通过自适应的限值调整，使得生产线的实时监控系统能够更加灵活、精准地检测到故障的发生，特别在钢铁制造、化工等低方差生产环境中得到了广泛应用。这种方法的创新之处在于， 能够在不需要大量计算的情况下，实时有效地检测设备的状态变化，并及时发出故障预警。
"""
# ===============================================

client = OpenAI(base_url=BASE_URL, api_key=DEEPSEEK_API_KEY)

async def run_mcp_and_llm():
    # 配置服务器参数，并捕获 stderr
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[MCP_SERVER_SCRIPT],
        env={**os.environ, "PYTHONIOENCODING": "utf-8"}
    )

    # 用于收集 stderr 输出
    stderr_lines = []

    try:
        # 使用 stdio_client，并手动处理 stderr（因为 StdioServerParameters 不直接支持）
        # 更简单的方法：使用 asyncio.subprocess 直接创建进程，但会破坏 MCP 的封装。
        # 我们改用 MCP 提供的 stdio_client，但通过重定向 stderr 到文件或打印。
        # 实际上，我们可以让服务器将 stderr 输出到控制台，这样就能看到错误。
        # 为此，我们不修改客户端，而是让服务器把错误写出来。
        
        # 直接使用 stdio_client，服务器端的 stderr 会输出到当前终端
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                print("✅ MCP 服务器连接成功")

                tools_result = await session.list_tools()
                mcp_tools = tools_result.tools
                print(f"📦 从 MCP 获取到 {len(mcp_tools)} 个工具: {[t.name for t in mcp_tools]}")

                openai_tools = []
                for tool in mcp_tools:
                    openai_tools.append({
                        "type": "function",
                        "function": {
                            "name": tool.name,
                            "description": tool.description,
                            "parameters": tool.inputSchema,
                        }
                    })

                messages = [{
                    "role": "user",
                    "content": f"请统计下面这段话中的中文字符个数（不含标点、英文、数字、空格）：\n\n{TEXT_CONTENT}"
                }]

                response = client.chat.completions.create(
                    model=MODEL,
                    messages=messages,
                    tools=openai_tools,
                    tool_choice="auto",
                    temperature=0.1
                )

                assistant_message = response.choices[0].message
                messages.append(assistant_message)

                if assistant_message.tool_calls:
                    for tool_call in assistant_message.tool_calls:
                        tool_name = tool_call.function.name
                        tool_args = json.loads(tool_call.function.arguments)
                        print(f"🔧 模型请求调用工具: {tool_name}, 参数: {tool_args}")

                        result = await session.call_tool(tool_name, tool_args)
                        tool_result = result.content[0].text if result.content else "0"
                        print(f"📊 MCP 返回结果: {tool_result}")

                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": tool_result
                        })

                    final_response = client.chat.completions.create(
                        model=MODEL,
                        messages=messages,
                        temperature=0.1
                    )
                    print("\n===== 模型最终回答 =====")
                    print(final_response.choices[0].message.content)
                else:
                    print("模型未调用工具，直接回答：", assistant_message.content)

    except Exception as e:
        print(f"❌ 客户端错误: {e}")
        # 尝试打印更多细节
        import traceback
        traceback.print_exc()
        # 提示用户手动运行服务器查看错误
        print("\n💡 请手动运行以下命令检查服务器是否有错误：")
        print(f"python {MCP_SERVER_SCRIPT}")

if __name__ == "__main__":
    asyncio.run(run_mcp_and_llm())