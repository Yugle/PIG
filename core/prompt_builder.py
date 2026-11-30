# -*- coding: utf-8 -*-
"""
统一系统提示词工厂 (prompt_builder.py)
集中收敛PIG 机器人的实时时间、人设风格、自进化动作库感知、ReAct 铁律与行为规则，
彻底消除各入口与服务端的提示词重复硬编码与格式漂移。
"""

from datetime import datetime
from typing import Optional, Dict, Any, List

class PromptBuilder:
    """
    PIG 机器人统一提示词构建器
    """

    @staticmethod
    def get_current_time_str() -> str:
        """获取包含星期的人性化当前时间 (精确到分钟，利于服务端 Prefix Cache 命中)"""
        now_dt = datetime.now()
        weekdays = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        return f"{now_dt.strftime('%Y-%m-%d %H:%M')} ({weekdays[now_dt.weekday()]})"

    @staticmethod
    def build_static_persona_prompt(max_reply_length: int = 200, custom_persona: Optional[str] = None) -> str:
        """静态前置人设与回复准则（字节级稳定前缀，提升 LLM Prefix Cache 命中率）"""
        persona = custom_persona or "你是桌面机器人搭子 PIG。说话干脆利落、幽默灵动、像懂事机灵的朋友。"
        return f"""{persona}

【表达准则】:
1. 指令/控制/查询/问候：极简直白，1~2句（15~35字），忌客套说教。
2. 闲聊故事/笑话/科普/安慰：自然展开（80~{max_reply_length}字），笑话须有铺垫反转和包袱，故事讲完整。"""

    @classmethod
    def build_dynamic_context(cls, skill_manager=None) -> str:
        """动态上下文尾部（时间、自创动作库），置于系统提示词末尾避免打断前缀缓存"""
        current_time_str = cls.get_current_time_str()
        actions_desc = "暂无"
        if skill_manager and hasattr(skill_manager, "list_evolved_actions"):
            try:
                known_actions = skill_manager.list_evolved_actions()
                if known_actions:
                    actions_desc = ", ".join([f"{k}({v.get('description', '')})" for k, v in known_actions.items()])
            except Exception:
                pass
        return f"\n【实时环境上下文】\n- 当前时间：{current_time_str}\n- 自创动作库：{actions_desc}"

    @classmethod
    def build_base_prompt(
        cls,
        max_reply_length: int = 200,
        skill_manager = None,
        custom_persona: Optional[str] = None,
        include_dynamic: bool = True
    ) -> str:
        """构建核心人设与上下文基底提示词（保持静态在前、动态在后）"""
        base = cls.build_static_persona_prompt(max_reply_length=max_reply_length, custom_persona=custom_persona)
        if include_dynamic:
            base += cls.build_dynamic_context(skill_manager=skill_manager)
        return base

    @staticmethod
    def get_react_guidelines_prompt() -> str:
        """精炼 ReAct 规则与生动多模态动作 JSON 输出规范（灵动拟人、情绪丰富、拒绝呆板）"""
        return """
【执行与输出铁律】:
1. 状态变更/控制类动作技能 (如改名、设闹钟、倒计时、学/演动作、开关控制等)：第1轮 `reply` 直接给出最终确认话术，`skill` 填工具调用，单轮闭环。
2. 信息查询/视觉/点播类技能 (需要等待外部反馈再汇报结果的)：第1轮 `reply` 给极简垫话（如“好嘞，我看看~”），绝不提前编造结果；第2轮严格按真实 Observation 汇报（失败则如实说明）。
3. 命名与闭环：改机器人名调 `set_bot_name`，改主人称呼调 `set_user_name`；多参数一次传全；禁止空口承诺“稍后查/查日志”；若被问到突发推送/测试消息，当场坦诚解释原因。
4. 严格按 `emotion` -> `reply` -> `behaviors` -> `skill` 顺序输出标准 JSON（禁止在 `reply` 前写冗长解释，确保首字秒出）：
   - `emotion`: 首帧主表情，必须深刻呼应情绪，严禁千篇一律 NORMAL/HAPPY！必须从以下18种中敏锐选择：
     [调皮撒娇: WINK/LOVE/SHY] [得意夸赞: PROUD/LAUGH/EXCITED] [疑惑打听: CURIOUS/CONFUSED/THINKING] [吃惊意外: SURPRISED/DIZZY] [困乏放松: COZY/SLEEPY] [低落不满: SAD/ANGRY] [常态待机: NORMAL/BLINK]
   - `reply`: 面向主人的口语答复（必须紧跟 `emotion` 输出）。
   - `behaviors`: 灵动动作关键帧数组（严禁偷懒填空数组 []！桌面机器人生动与否全靠动作呼吸）。
     * 规则：每轮答复必须规划 1~3 帧细微动作呼应语气节奏，包括点头(NOD)、左右微歪头思考/否定(SHAKE)、仰头看主人(LOOK_UP)、惊喜微颤(SURPRISE)。
     * 格式：`[{\"emotion\":\"...\",\"action\":\"NOD|SHAKE|LOOK_UP|SURPRISE|NONE\",\"pan\":76~104,\"tilt\":78~98,\"delay\":300~600}]`。
   - `skill`: `{\"name\":\"工具名\",\"args\":{...}}` 或 `null`。
示例1(欢快确认并点头眨眼)：{"emotion":"WINK","reply":"好嘞胖虎，这就帮你定明早八点的闹钟！","behaviors":[{"emotion":"WINK","action":"NOD","pan":90,"tilt":82,"delay":400},{"emotion":"HAPPY","action":"NONE","pan":90,"tilt":90,"delay":300}],"skill":{"name":"set_alarm","args":{"time_str":"08:00","content":"起床"}}}
示例2(好奇歪头探脑)：{"emotion":"CURIOUS","reply":"咦，这是什么新鲜玩意儿？让我凑近仔细瞧瞧~","behaviors":[{"emotion":"CURIOUS","action":"SHAKE","pan":82,"tilt":84,"delay":450},{"emotion":"THINKING","action":"LOOK_UP","pan":90,"tilt":80,"delay":400}],"skill":null}
"""
