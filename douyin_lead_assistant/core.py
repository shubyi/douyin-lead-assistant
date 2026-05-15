from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterable
import csv
import json
import re
from urllib.parse import quote_plus


DOUYIN_SEARCH_URL = "https://www.douyin.com/search/{keyword}?type=video"


@dataclass
class KeywordSet:
    direction: str
    core_keywords: list[str]
    intent_keywords: list[str]
    scenario_keywords: list[str]
    exclude_keywords: list[str]

    def all_positive(self) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for group in (self.core_keywords, self.intent_keywords, self.scenario_keywords):
            for item in group:
                item = item.strip()
                if item and item not in seen:
                    seen.add(item)
                    out.append(item)
        return out


def split_direction(direction: str) -> list[str]:
    parts = re.split(r"[\s,，、/|；;]+", direction.strip())
    return [p for p in parts if p]


def generate_keywords(direction: str) -> KeywordSet:
    """Rule-based keyword expansion. Safe, offline, deterministic MVP."""
    base = split_direction(direction)
    if not base:
        base = [direction.strip()] if direction.strip() else ["行业服务"]

    commercial_modifiers = [
        "推荐", "靠谱", "价格", "多少钱", "报价", "避坑", "流程", "方案", "服务", "咨询",
        "怎么做", "哪家好", "本地", "附近", "合作", "代办", "案例", "经验",
    ]
    intent_keywords = [
        "多少钱", "怎么联系", "求推荐", "想了解", "需要", "有没有", "报价", "私信", "咨询",
        "哪里找", "哪家靠谱", "能不能", "怎么做", "合作", "加我", "发我", "求带",
    ]
    scenario_suffixes = [
        "新手", "避坑", "真实案例", "费用", "流程", "注意事项", "教程", "经验分享", "本地服务",
    ]
    exclude_keywords = ["广告", "骗子", "段子", "无关", "骂", "表情包", "已解决"]

    core: list[str] = []
    scenarios: list[str] = []
    for b in base:
        core.append(b)
        for m in commercial_modifiers[:8]:
            core.append(f"{b} {m}")
        for s in scenario_suffixes:
            scenarios.append(f"{b} {s}")

    return KeywordSet(
        direction=direction,
        core_keywords=_dedupe(core),
        intent_keywords=_dedupe(intent_keywords),
        scenario_keywords=_dedupe(scenarios),
        exclude_keywords=exclude_keywords,
    )


def _dedupe(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        item = item.strip()
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def douyin_search_url(keyword: str) -> str:
    return DOUYIN_SEARCH_URL.format(keyword=quote_plus(keyword))


@dataclass
class CommentLead:
    line_no: int
    content: str
    matched_keywords: list[str]
    excluded_keywords: list[str]
    score: int
    intent_level: str
    need_type: str
    suggested_reply: str


def analyze_comment(content: str, keyword_set: KeywordSet, line_no: int = 0) -> CommentLead:
    text = content.strip()
    positives = keyword_set.all_positive()
    matched = [kw for kw in positives if kw and kw.lower() in text.lower()]
    excluded = [kw for kw in keyword_set.exclude_keywords if kw in text]

    score = 0
    score += min(35, len(matched) * 8)

    strong_patterns = ["多少钱", "报价", "怎么联系", "需要", "想了解", "求推荐", "哪家靠谱", "有没有", "合作", "私信"]
    medium_patterns = ["怎么做", "流程", "哪里", "推荐", "靠谱吗", "能不能", "费用"]
    location_pattern = r"(北京|上海|广州|深圳|杭州|成都|重庆|武汉|南京|苏州|天津|西安|长沙|郑州|青岛|宁波|佛山|东莞|合肥|福州|厦门|济南|昆明|南昌|无锡|常州|[\u4e00-\u9fa5]{2,4}市)"

    if any(p in text for p in strong_patterns):
        score += 35
    if any(p in text for p in medium_patterns):
        score += 18
    if re.search(location_pattern, text):
        score += 12
    if re.search(r"\d+\s*(元|块|万|k|K)", text):
        score += 10
    if "？" in text or "?" in text:
        score += 5
    if excluded:
        score -= 25
    if len(text) < 4:
        score -= 15

    score = max(0, min(100, score))
    if score >= 80:
        level = "高"
    elif score >= 60:
        level = "中"
    elif score >= 40:
        level = "低"
    else:
        level = "无"

    need_type = infer_need_type(text, keyword_set)
    reply = suggest_reply(text, need_type, level)

    return CommentLead(
        line_no=line_no,
        content=text,
        matched_keywords=matched,
        excluded_keywords=excluded,
        score=score,
        intent_level=level,
        need_type=need_type,
        suggested_reply=reply,
    )


def infer_need_type(text: str, keyword_set: KeywordSet) -> str:
    for base in split_direction(keyword_set.direction):
        if base in text:
            return base
    if any(x in text for x in ["多少钱", "报价", "费用", "价格"]):
        return "价格咨询"
    if any(x in text for x in ["流程", "怎么做", "教程"]):
        return "流程咨询"
    if any(x in text for x in ["推荐", "哪家靠谱", "哪里找"]):
        return "服务推荐"
    return "泛需求"


def suggest_reply(text: str, need_type: str, level: str) -> str:
    if level in {"高", "中"}:
        return f"可以先按你的情况判断一下。你现在主要关注的是“{need_type}”吗？如果方便，可以补充城市、预算/规模和预计时间，我再帮你拆一下适合的方案。"
    if level == "低":
        return f"这个问题可以从“{need_type}”的适用场景、费用和风险点三个方面先判断，建议先明确自己的具体需求。"
    return "暂不建议主动触达，可作为内容选题或评论区需求观察样本。"


def analyze_comments_file(path: Path, keyword_set: KeywordSet) -> list[CommentLead]:
    leads: list[CommentLead] = []
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        leads.append(analyze_comment(line, keyword_set, idx))
    return sorted(leads, key=lambda x: x.score, reverse=True)


def write_outputs(leads: list[CommentLead], output_dir: Path, prefix: str = "comments_analysis") -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{prefix}.json"
    csv_path = output_dir / f"{prefix}.csv"
    md_path = output_dir / f"{prefix}.md"

    json_path.write_text(json.dumps([asdict(x) for x in leads], ensure_ascii=False, indent=2), encoding="utf-8")
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(asdict(leads[0]).keys()) if leads else ["line_no", "content", "score"])
        writer.writeheader()
        for lead in leads:
            row = asdict(lead)
            row["matched_keywords"] = "|".join(row["matched_keywords"])
            row["excluded_keywords"] = "|".join(row["excluded_keywords"])
            writer.writerow(row)

    lines = ["# 评论线索分析结果", ""]
    for lead in leads[:50]:
        lines.extend([
            f"## #{lead.line_no} 分数 {lead.score} / 意图 {lead.intent_level}",
            f"评论：{lead.content}",
            f"需求类型：{lead.need_type}",
            f"命中关键词：{', '.join(lead.matched_keywords) or '无'}",
            f"建议回复：{lead.suggested_reply}",
            "",
        ])
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return {"json": json_path, "csv": csv_path, "md": md_path}
