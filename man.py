#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys
import time
import requests
import urllib3
from collections import Counter
from datetime import datetime, timedelta

sys.stdout.reconfigure(line_buffering=True)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# --- 全局实时战绩追踪 ---
stats = {
    "last_qh": None,
    "last_pred_combos": [],
    "last_pred_time": "",
    "total": 0,        
    "hits": 0,         
    "curr_win": 0,     
    "curr_lose": 0,    
    "max_win": 0,      
    "max_lose": 0      
}

def update_stats(curr_zh):
    if stats["last_qh"] is None: return None 
    stats["total"] += 1
    is_hit = curr_zh in stats["last_pred_combos"]
    
    if is_hit:
        stats["hits"] += 1
        stats["curr_win"] += 1
        stats["curr_lose"] = 0
        if stats["curr_win"] > stats["max_win"]: stats["max_win"] = stats["curr_win"]
    else:
        stats["curr_lose"] += 1
        stats["curr_win"] = 0
        if stats["curr_lose"] > stats["max_lose"]: stats["max_lose"] = stats["curr_lose"]
    return is_hit

def run_analysis():
    LIMIT = 10000 
    try:
        url = f"https://jnd28.pw/api/kj?limit={LIMIT}"
        # 缩短一点超时时间，避免网络卡死等太久
        resp = requests.get(url, timeout=10, verify=False)
        data = resp.json().get("data", [])
    except Exception:
        return None, "网络超时或断开", False

    if not data or len(data) < 3:
        return None, "数据不足", False

    # 1. 当前最新信息
    latest_item = data[0]
    latest_qh = latest_item["qh"]
    raw_time = latest_item["time"]
    curr_zh = latest_item.get("zh", "")
    
    try:
        dt_current = datetime.strptime(raw_time, "%H:%M:%S")
        next_time_str = (dt_current + timedelta(seconds=210)).strftime("%H:%M:%S")
    except:
        next_time_str = "未知"

    # 2. 计算当前这期的预测
    target_records = []
    latest_time_minute = raw_time[:5]
    
    for i in range(1, len(data)):
        if data[i].get("time", "")[:5] == latest_time_minute:
            try:
                target_records.append({
                    "next_zh": data[i-1].get("zh", ""),
                    "next_he": int(data[i-1].get("he", 0))
                })
            except: pass
            
    if not target_records:
        return latest_qh, "无历史匹配数据", False
        
    zh_counter = Counter(r["next_zh"] for r in target_records)
    top3_zh = zh_counter.most_common(3) 
    top3_combos = [c for c, _ in top3_zh]
    
    # 3. 验证上一把
    is_new_qh = latest_qh != stats["last_qh"]
    battle_text = ""
    
    if is_new_qh:
        hit_status = update_stats(curr_zh)
        if hit_status is not None:
            status_str = "✅ 命中" if hit_status else "❌ 未中"
            battle_text = f"📝 上期复盘 ({stats['last_pred_time']}): 预测[{'|'.join(stats['last_pred_combos'])}] ➔ 开奖[{curr_zh}] {status_str}\n"
            battle_text += "-" * 50 + "\n"
            
    # 4. 计算当前实时胜率
    hit_rate = (stats["hits"] / stats["total"] * 100) if stats["total"] > 0 else 0.0

    # 5. 组装极简输出
    output = "\n" + "=" * 50 + "\n"
    if battle_text:
        output += battle_text
        
    output += f"⏰ 当前: {raw_time} (期号:{latest_qh})\n"
    output += f"📊 实时战绩: 已测{stats['total']}期 命中率{hit_rate:.1f}%\n"
    output += f"🔥 连中: {stats['curr_win']} | 连错: {stats['curr_lose']} | 最高: 连中{stats['max_win']} / 连错{stats['max_lose']}\n"
    output += "-" * 50 + "\n"
    output += f"🎯 预测下一期 (开奖时间 {next_time_str}):\n"
    
    for i, (combo, count) in enumerate(top3_zh, 1):
        hes = sorted(list(set([r["next_he"] for r in target_records if r["next_zh"] == combo])))
        hes_str = ", ".join(map(str, hes))
        output += f"  [{i}] {combo} ({count}次) ➔ 和值: {hes_str}\n"
        
    output += "=" * 50 + "\n"
    
    return latest_qh, output, is_new_qh

def main():
    print("🚀 极简监控已启动，等待新数据中...\n")
    
    while True:
        try:
            latest_qh, result_text, is_new_qh = run_analysis()
            now_str = datetime.now().strftime('%H:%M:%S')
            
            if latest_qh and is_new_qh:
                stats["last_qh"] = latest_qh
                
                if "预测下一期" in result_text:
                    lines = result_text.split("\n")
                    pred_combos = []
                    for line in lines:
                        if line.strip().startswith("["):
                            combo = line.split("]")[1].split("(")[0].strip()
                            pred_combos.append(combo)
                    stats["last_pred_combos"] = pred_combos
                    
                    curr_time = result_text.split("当前: ")[1].split(" ")[0]
                    stats["last_pred_time"] = curr_time
                
                print("\n" * 2) 
                print(result_text)
                
            elif not latest_qh:
                print(f"\r[{now_str}] ⚠ {result_text}，重试中...", end="", flush=True)
            else:
                print(f"\r[{now_str}] 监控中...最新期 {latest_qh}，等待新开奖...", end="", flush=True)
                
        except Exception:
            pass
        time.sleep(5) # 改成5秒查一次，如果服务器延迟，能更快抓取到新数据

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n🛑 脚本已停止。")
