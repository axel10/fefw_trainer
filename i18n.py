# -*- coding: utf-8 -*-
"""
Localization helpers and zh/ja/en translation tables for FEFW Trainer.
"""
import ctypes

LANG_LABELS = {"中文": "zh", "日本語": "ja", "English": "en"}
LABEL_BY_LANG = {v: k for k, v in LANG_LABELS.items()}


def detect_windows_ui_language() -> str:
    """Detect UI language ('zh', 'ja', or 'en') purely from Windows UI locale."""
    try:
        primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
        if primary == 0x04:
            return "zh"
        if primary == 0x11:
            return "ja"
    except Exception:
        pass
    return "en"


def tr(lang: str, key: str, **kwargs) -> str:
    table = TRANSLATIONS.get(key)
    if table is None:
        text = key
    else:
        text = table.get(lang) or table.get("en") or table.get("zh") or key
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text


STAT_NAMES_I18N = {
    "zh": ("HP成长", "力", "魔", "技", "速", "幸", "耐物", "耐魔", "魅"),
    "ja": ("HP成長", "力", "魔", "技", "速", "幸", "守備", "魔防", "魅力"),
    "en": ("HP Grw", "Str", "Mag", "Dex", "Spd", "Lck", "Def", "Res", "Cha"),
}

RELIANCE_AFFINITY_I18N = {
    "zh": {0: "-", 1: "普通", 2: "微良", 3: "良好", 4: "最良"},
    "ja": {0: "-", 1: "普通", 2: "やや良", 3: "良好", 4: "最良"},
    "en": {0: "-", 1: "Normal", 2: "Good", 3: "Great", 4: "Best"},
}

RELIANCE_RANK_I18N = {
    "zh": {1: "无 (1)", 2: "C (2)", 3: "B (3)", 4: "A (4)", 5: "S (5)"},
    "ja": {1: "なし (1)", 2: "C (2)", 3: "B (3)", 4: "A (4)", 5: "S (5)"},
    "en": {1: "None (1)", 2: "C (2)", 3: "B (3)", 4: "A (4)", 5: "S (5)"},
}

TRANSLATIONS: dict[str, dict[str, str]] = {
    # App / Top bar
    "app.title": {
        "zh": "FEFW 火焰纹章：万紫千红 修改器 v1.3",
        "ja": "FEFW ファイアーエムブレム リアルタイムトレーナー v1.3",
        "en": "FEFW Real-Time Trainer v1.3",
    },
    "top.process_status": {
        "zh": "进程状态",
        "ja": "プロセス状態",
        "en": "Process Status",
    },
    "top.ui_lang": {
        "zh": "界面语言:",
        "ja": "表示言語:",
        "en": "Language:",
    },
    "status.searching": {
        "zh": "正在查找 fefw.exe ...",
        "ja": "fefw.exe を検索中...",
        "en": "Searching for fefw.exe ...",
    },
    "status.not_found": {
        "zh": "未检测到 fefw.exe（请先启动游戏）",
        "ja": "fefw.exe が見つかりません（先にゲームを起動してください）",
        "en": "fefw.exe not detected (please launch the game first)",
    },
    "status.waiting_save": {
        "zh": "已连接 fefw.exe (PID: {pid}) - 等待加载存档",
        "ja": "fefw.exe に接続済み (PID: {pid}) - セーブデータ読込待ち",
        "en": "Attached to fefw.exe (PID: {pid}) - Waiting for save data",
    },
    "status.monitoring": {
        "zh": "已连接 fefw.exe (PID: {pid}) - 实时监控中",
        "ja": "fefw.exe に接続済み (PID: {pid}) - リアルタイム監視中",
        "en": "Attached to fefw.exe (PID: {pid}) - Monitoring",
    },
    "counts.fmt": {
        "zh": "我方(出战): {p}   我方(营地): {r}   敌方: {e}   友军: {a}",
        "ja": "自軍(出撃): {p}   自軍(拠点): {r}   敵軍: {e}   友軍: {a}",
        "en": "Player(Deployed): {p}   Player(Camp): {r}   Enemy: {e}   Ally: {a}",
    },

    # Notebook tabs
    "tab.main": {
        "zh": "  实时修改 & 单位  ",
        "ja": "  リアルタイム & ユニット  ",
        "en": "  Real-Time & Units  ",
    },
    "tab.gmap": {
        "zh": "  大地图 & 鉴赏  ",
        "ja": "  ワールドマップ & ギャラリー  ",
        "en": "  World Map & Gallery  ",
    },
    "tab.encounter": {
        "zh": "  自定义遭遇战 [需要Mod]  ",
        "ja": "  カスタム遭遇戦 [Mod必須]  ",
        "en": "  Custom Encounter [Mod]  ",
    },

    # Main tab - Real-time locks
    "lock.frame": {
        "zh": "实时锁定功能（无需重启游戏）",
        "ja": "リアルタイム固定機能（再起動不要）",
        "en": "Real-Time Locks (No Restart Required)",
    },
    "lock.god_player": {
        "zh": "我方不掉血（锁当前最高HP）",
        "ja": "自軍HP減らない（現在最大HP固定）",
        "en": "Player God Mode (Lock Peak HP)",
    },
    "lock.ohk": {
        "zh": "一击必杀（敌方血量锁定为 1）",
        "ja": "一撃必殺（敵HPを1に固定）",
        "en": "One-Hit Kill (Lock Enemy HP to 1)",
    },
    "lock.inf_action": {
        "zh": "我方无限行动（待机自动刷新）",
        "ja": "自軍無限行動（待機後に自動再行動）",
        "en": "Infinite Actions (Auto-Refresh)",
    },
    "lock.weaken_enemy": {
        "zh": "敌方弱化（全属性清零/必中破防）",
        "ja": "敵弱体化（全能力0・必中）",
        "en": "Weaken Enemies (Zero All Stats)",
    },
    "lock.god_ally": {
        "zh": "绿军友军不掉血",
        "ja": "友軍（緑軍）HP減らない",
        "en": "Ally God Mode",
    },
    "lock.exp99": {
        "zh": "一战升级（我方经验锁定 99）",
        "ja": "1戦でレベルアップ（経験値99固定）",
        "en": "Level Up Every Battle (Lock EXP 99)",
    },
    "lock.inf_weapons": {
        "zh": "无限武器耐久",
        "ja": "武器耐久無限",
        "en": "Infinite Weapon Durability",
    },
    "lock.inf_magic": {
        "zh": "无限魔法次数",
        "ja": "魔法回数無限",
        "en": "Infinite Magic Uses",
    },
    "lock.inf_medicine": {
        "zh": "无限药品次数",
        "ja": "傷薬など道具回数無限",
        "en": "Infinite Consumable Uses",
    },
    "lock.freeze_gmap": {
        "zh": "冻结大地图回合（锁当前日期）",
        "ja": "ワールドマップ経過凍結（現在日時固定）",
        "en": "Freeze World Map Time (Lock Date)",
    },
    "lock.gmap_move10": {
        "zh": "大地图移动力改为 10（原为 3）",
        "ja": "ワールドマップ移動力10（通常3）",
        "en": "World Map Move = 10 (Default 3)",
    },
    "lock.divine_sand": {
        "zh": "锁定天刻之白沙为 100（无限加护）",
        "ja": "天刻の拍動/白砂 100固定",
        "en": "Lock Divine Pulse Sand to 100",
    },
    "lock.gmap_no_encount": {
        "zh": "大地图路过敌兵不遇敌（免战）[需要Mod: FefwTrainerMods]",
        "ja": "マップ上で敵に接触しても戦闘回避 [Mod: FefwTrainerMods]",
        "en": "No Random Map Encounters [Mod: FefwTrainerMods]",
    },
    "lock.gmap_free_resonance": {
        "zh": "大地图刃鸣无消耗 & 100%刷怪",
        "ja": "刃鳴り消費なし & 敵出現率100%",
        "en": "Free Map Resonance & 100% Spawn",
    },
    "lock.anna_shop_all": {
        "zh": "全图鉴商店（达古扎道具店卖全道具 / 武器店卖全武器，无限库存）",
        "ja": "全品揃えショップ（ダグザ道具屋・武器屋で全アイテム販売＆在庫無限）",
        "en": "All-Item Shop (Dagzion Item & Weapon Shops, Unlimited Stock)",
    },
    "lock.class_exam_pass": {
        "zh": "兵种考试 100% 合格 [需要Mod: FefwTrainerMods]",
        "ja": "兵種試験 100% 合格 [Mod: FefwTrainerMods]",
        "en": "100% Class Exam Pass Rate [Mod: FefwTrainerMods]",
    },

    # Multipliers
    "mult.frame": {
        "zh": "获取倍率调节 [需要Mod: FefwTrainerMods]（Hook 模式，仅对我方有效，1 = 原倍）",
        "ja": "獲得倍率調整 [Mod: FefwTrainerMods]（Hookモード・自軍のみ・1=等倍）",
        "en": "Gain Multipliers [Mod: FefwTrainerMods] (Hook, Player Only, 1 = Normal)",
    },
    "mult.exp": {"zh": "经验值倍率:", "ja": "経験値倍率:", "en": "EXP Mult:"},
    "mult.class": {"zh": "兵种熟练度:", "ja": "兵種熟練度:", "en": "Class Mastery:"},
    "mult.weapon": {"zh": "武器熟练度:", "ja": "武器熟練度:", "en": "Weapon Mastery:"},
    "mult.unit_suffix": {"zh": "倍", "ja": "倍", "en": "x"},
    "mult.reset": {"zh": "重置 1x", "ja": "1倍に戻す", "en": "Reset 1x"},

    # Level-up control
    "lu.frame": {
        "zh": "升级能力提升 [需要Mod: FefwTrainerMods]（Hook 模式，不达标自动重随并择优）",
        "ja": "レベルアップ成長保証 [Mod: FefwTrainerMods]（Hookモード・条件未満は自動リロール）",
        "en": "Level-Up Reroll [Mod: FefwTrainerMods] (Hook, Auto-Reroll Below Min Gains)",
    },
    "lu.enable": {"zh": "启用保底提升", "ja": "最低成長保証を有効化", "en": "Enable Min Gains"},
    "lu.min_gains": {"zh": "至少提升能力数:", "ja": "最低上昇項目数:", "en": "Min Gains:"},
    "lu.stat_unit": {"zh": "项", "ja": "項目", "en": "stats"},
    "lu.max_attempts": {"zh": "最多尝试:", "ja": "最大試行:", "en": "Max Rerolls:"},
    "lu.attempt_unit": {"zh": "次", "ja": "回", "en": "tries"},

    # Hook / DLL common labels
    "hook.disconnected": {"zh": "Hook 未连接", "ja": "Hook 未接続", "en": "Hook Disconnected"},
    "hook.connected": {"zh": "Hook 已连接", "ja": "Hook 接続済み", "en": "Hook Connected"},
    "dll.disconnected": {"zh": "DLL 未连接", "ja": "DLL 未接続", "en": "DLL Disconnected"},
    "dll.disconnected_restart": {
        "zh": "DLL 未连接(重启生效)",
        "ja": "DLL 未接続(再起動で有効)",
        "en": "DLL Disconnected (Restart Req.)",
    },
    "dll.connected": {"zh": "DLL 已连接", "ja": "DLL 接続済み", "en": "DLL Connected"},

    # Batch actions
    "batch.frame": {
        "zh": "一键强化（针对当前所有我方角色）",
        "ja": "一括強化（現在の自軍全ユニット対象）",
        "en": "Batch Enhance (All Current Player Units)",
    },
    "batch.boost_all": {"zh": "全员属性 +10", "ja": "全員全能力 +10", "en": "All Stats +10"},
    "batch.max_mastery": {"zh": "全员熟练度拉满 (S+)", "ja": "全員熟練度最大 (S+)", "en": "Max All Mastery (S+)"},
    "batch.exp99": {"zh": "全员经验设为 99", "ja": "全員経験値 99", "en": "Set All EXP 99"},
    "batch.refresh_act": {"zh": "刷新我方行动", "ja": "自軍行動回復", "en": "Refresh Actions"},
    "batch.reset_peak": {"zh": "重置峰值血量", "ja": "最大HP記録リセット", "en": "Reset Peak HP"},
    "batch.restore_normal": {"zh": "全员还原正常能力", "ja": "全員能力を正常値に戻す", "en": "Restore Normal Stats"},

    # Gold editor
    "gold.frame": {
        "zh": "金钱编辑（军资金 / 所持金）",
        "ja": "所持金編集（軍資金）",
        "en": "Gold Editor",
    },
    "gold.cur_empty": {"zh": "当前金钱: - G", "ja": "現在所持金: - G", "en": "Current Gold: - G"},
    "gold.cur_val": {"zh": "当前金钱: {val:,} G", "ja": "現在所持金: {val:,} G", "en": "Current Gold: {val:,} G"},
    "gold.read": {"zh": "读取", "ja": "読込", "en": "Read"},
    "gold.set": {"zh": "设置", "ja": "設定", "en": "Set"},
    "gold.max": {"zh": "最大 (9999999)", "ja": "最大 (9999999)", "en": "Max (9999999)"},
    "gold.lock": {"zh": "锁定金钱为 9999999", "ja": "所持金を 9999999 に固定", "en": "Lock Gold at 9999999"},

    # Honor editor
    "honor.frame": {
        "zh": "名声编辑（名声值）",
        "ja": "名声編集（名声値）",
        "en": "Honor / Renown Editor",
    },
    "honor.cur_empty": {"zh": "当前名声: -", "ja": "現在名声値: -", "en": "Current Honor: -"},
    "honor.cur_val": {"zh": "当前名声: {val:,}", "ja": "現在名声値: {val:,}", "en": "Current Honor: {val:,}"},
    "honor.read": {"zh": "读取", "ja": "読込", "en": "Read"},
    "honor.set": {"zh": "设置", "ja": "設定", "en": "Set"},
    "honor.max": {"zh": "最大 (999999)", "ja": "最大 (999999)", "en": "Max (999999)"},
    "honor.lock": {"zh": "锁定名声为 999999", "ja": "名声値を 999999 に固定", "en": "Lock Honor at 999999"},

    # Karma Shards (Fragment) editor
    "fragment.frame": {
        "zh": "因果碎片编辑（因果碎片）",
        "ja": "因果の欠片編集（因果の欠片）",
        "en": "Karma Shards Editor",
    },
    "fragment.cur_empty": {"zh": "当前碎片: -", "ja": "現在欠片: -", "en": "Current Shards: -"},
    "fragment.cur_val": {"zh": "当前碎片: {val:,}", "ja": "現在欠片: {val:,}", "en": "Current Shards: {val:,}"},
    "fragment.read": {"zh": "读取", "ja": "読込", "en": "Read"},
    "fragment.set": {"zh": "设置", "ja": "設定", "en": "Set"},
    "fragment.max": {"zh": "最大 (99999)", "ja": "最大 (99999)", "en": "Max (99999)"},
    "fragment.lock": {"zh": "锁定因果碎片为 99999", "ja": "因果の欠片を 99999 に固定", "en": "Lock Shards at 99999"},

    # Unit monitor
    "mon.frame": {
        "zh": "单位监控（选中任意单位可查看/强化属性）",
        "ja": "ユニット監視（選択して能力確認・強化）",
        "en": "Unit Monitor (Select a Unit to Inspect / Enhance)",
    },
    "mon.name_lang": {"zh": "角色名语言:", "ja": "キャラ名言語:", "en": "Name Language:"},
    "mon.search": {"zh": "搜索:", "ja": "検索:", "en": "Search:"},
    "mon.col_force": {"zh": "阵营", "ja": "所属", "en": "Force"},
    "mon.col_name": {"zh": "角色名", "ja": "名前", "en": "Name"},
    "mon.col_hp": {"zh": "当前HP", "ja": "現在HP", "en": "HP"},
    "mon.col_peak": {"zh": "锁定峰值", "ja": "固定上限", "en": "Peak"},
    "mon.detail_empty": {
        "zh": "未选中单位（点击上方列表查看 9 项属性）",
        "ja": "ユニット未選択（上のリストから選択して能力を表示）",
        "en": "No unit selected (click a unit above to view 9 stats)",
    },
    "mon.boost_sel": {"zh": "选中单位属性+5", "ja": "選択ユニット能力+5", "en": "Selected Stats +5"},
    "mon.restore_sel": {"zh": "还原正常能力", "ja": "正常能力に戻す", "en": "Restore Stats"},
    "mon.mastery_sel": {"zh": "选中熟练度拉满", "ja": "選択熟練度最大", "en": "Max Mastery"},
    "mon.support_edit": {"zh": "支援值编辑...", "ja": "支援値編集...", "en": "Support Editor..."},
    "mon.mount_bond_edit": {"zh": "坐骑好感...", "ja": "騎乗友好度...", "en": "Mount Bond..."},
    "mon.recruit_ally": {"zh": "任意队友加入/离队...", "ja": "任意仲間加入/離脱...", "en": "Recruit / Dismiss..."},
    "mon.stat_edit": {"zh": "数值/等级编辑...", "ja": "能力・Lv編集...", "en": "Edit Stats & Lv..."},

    "force.player": {"zh": "我方(出战)", "ja": "自軍(出撃)", "en": "Player(Deploy)"},
    "force.reserve": {"zh": "我方(营地)", "ja": "自軍(拠点)", "en": "Player(Camp)"},
    "force.enemy": {"zh": "敌方", "ja": "敵軍", "en": "Enemy"},
    "force.ally": {"zh": "友军", "ja": "友軍", "en": "Ally"},
    "force.other": {"zh": "其他", "ja": "その他", "en": "Other"},

    # Gmap Date
    "date.frame": {
        "zh": "大地图日期控制（倒转 / 修改，建议先手动存档）",
        "ja": "ワールドマップ日時制御（巻き戻し・変更／事前に手動セーブ推奨）",
        "en": "World Map Date Control (Rewind / Edit — Save Manually First)",
    },
    "date.cur_empty": {
        "zh": "当前日期: -   |   截止日期: -",
        "ja": "現在日時: -   |   期限日時: -",
        "en": "Current Date: -   |   Deadline: -",
    },
    "date.cur_val": {
        "zh": "当前日期: {cur}   |   截止日期: {dl}",
        "ja": "現在日時: {cur}   |   期限日時: {dl}",
        "en": "Current Date: {cur}   |   Deadline: {dl}",
    },
    "date.rev_1h": {"zh": "倒转 1 小时", "ja": "1時間戻す", "en": "-1 Hour"},
    "date.rev_6h": {"zh": "倒转 6 小时", "ja": "6時間戻す", "en": "-6 Hours"},
    "date.rev_1d": {"zh": "倒转 1 天", "ja": "1日戻す", "en": "-1 Day"},
    "date.rev_7d": {"zh": "倒转 7 天", "ja": "7日戻す", "en": "-7 Days"},
    "date.fwd_1d": {"zh": "前进 1 天", "ja": "1日進める", "en": "+1 Day"},
    "date.y": {"zh": "年", "ja": "年", "en": "Y"},
    "date.m": {"zh": "月", "ja": "月", "en": "M"},
    "date.d": {"zh": "日", "ja": "日", "en": "D"},
    "date.h": {"zh": "时", "ja": "時", "en": "h"},
    "date.min": {"zh": "分", "ja": "分", "en": "m"},
    "date.s": {"zh": "秒", "ja": "秒", "en": "s"},
    "date.read_cur": {"zh": "读取当前", "ja": "現在値読込", "en": "Read Current"},
    "date.apply": {"zh": "应用修改", "ja": "変更を適用", "en": "Apply"},

    # Gmap Enemy Spawn
    "spawn.frame": {
        "zh": "大地图遭遇战生成 / 消除 [需要Mod: GmapEnemySpawn]（无需重编游戏）",
        "ja": "ワールドマップ遭遇戦 生成 / 消去 [Mod: GmapEnemySpawn]（再ビルド不要）",
        "en": "World Map Encounter Spawn / Clear [Mod: GmapEnemySpawn]",
    },
    "spawn.pos": {"zh": "位置:", "ja": "場所:", "en": "Location:"},
    "spawn.mode_near": {"zh": "主角附近据点", "ja": "主人公付近の拠点", "en": "Near Protagonist"},
    "spawn.mode_rand": {"zh": "全图随机据点", "ja": "全マップランダム", "en": "Random Map Spot"},
    "spawn.mode_res": {"zh": "免费触发刃鸣", "ja": "無料刃鳴り発動", "en": "Free Resonance"},
    "spawn.type": {"zh": "类型:", "ja": "種類:", "en": "Type:"},
    "spawn.btype_map": {"zh": "棋盘地图战", "ja": "通常マップ戦", "en": "Tactical Map"},
    "spawn.btype_inst": {"zh": "指示战(可跳过)", "ja": "指示戦(スキップ可)", "en": "Command Battle (Skippable)"},
    "spawn.count": {"zh": "数量:", "ja": "数:", "en": "Count:"},
    "spawn.level": {"zh": "等级(0=默认):", "ja": "Lv(0=既定):", "en": "Lv(0=Def):"},
    "spawn.btn_spawn": {"zh": "立即生成", "ja": "今すぐ生成", "en": "Spawn Now"},
    "spawn.clear_count": {"zh": "消除数量:", "ja": "消去数:", "en": "Clear Count:"},
    "spawn.btn_clear_n": {"zh": "消除指定数量", "ja": "指定数を消去", "en": "Clear Count"},
    "spawn.btn_clear_all": {"zh": "消除全部遭遇战", "ja": "全遭遇戦を消去", "en": "Clear All"},
    "spawn.cur_empty": {"zh": "当前遭遇战: -", "ja": "現在の遭遇戦: -", "en": "Encounters: -"},
    "spawn.cur_val": {"zh": "当前遭遇战: {cnt}", "ja": "現在の遭遇戦: {cnt}", "en": "Encounters: {cnt}"},
    "spawn.need_dll_update": {"zh": "当前遭遇战: 需更新DLL", "ja": "現在の遭遇戦: DLL更新が必要", "en": "Encounters: Update DLL"},
    "spawn.cleared_fmt": {"zh": "已消除 -{n} (剩余 {rem})", "ja": "消去 -{n} (残り {rem})", "en": "Cleared -{n} (Rem: {rem})"},
    "spawn.spawned_fmt": {"zh": "已生成 +{n} (累计 {tot})", "ja": "生成 +{n} (累計 {tot})", "en": "Spawned +{n} (Total: {tot})"},
    "spawn.enter_gmap": {"zh": "请先进入大地图", "ja": "先にワールドマップへ移動してください", "en": "Enter World Map first"},
    "spawn.no_clear_target": {"zh": "当前无可消除遭遇战", "ja": "消去可能な遭遇戦がありません", "en": "No encounters to clear"},
    "spawn.no_spawn_spot": {"zh": "当前无可刷怪据点", "ja": "出現可能な拠点がありません", "en": "No spawn spots available"},
    "spawn.spawning": {"zh": "正在生成...", "ja": "生成中...", "en": "Spawning..."},
    "spawn.clearing": {"zh": "正在消除...", "ja": "消去中...", "en": "Clearing..."},

    # Recall / Gallery
    "recall.frame": {
        "zh": "鉴赏解锁（写入内存后在游戏中保存即可持久化）",
        "ja": "ギャラリー解放（メモリ書込後にゲーム内でセーブすると永続化）",
        "en": "Gallery Unlock (Save in-game after unlocking to persist)",
    },
    "recall.unlock_event": {"zh": "解锁全部事件鉴赏", "ja": "全イベント回想を解放", "en": "Unlock All Events"},
    "recall.unlock_movie": {"zh": "解锁全部动画鉴赏", "ja": "全ムービーを解放", "en": "Unlock All Movies"},
    "recall.unlock_support": {"zh": "解锁全部支援鉴赏", "ja": "全支援会話を解放", "en": "Unlock All Supports"},
    "recall.cat_event": {"zh": "事件鉴赏", "ja": "イベント回想", "en": "Event Gallery"},
    "recall.cat_movie": {"zh": "动画鉴赏", "ja": "ムービー", "en": "Movie Gallery"},
    "recall.cat_support": {"zh": "支援鉴赏", "ja": "支援会話", "en": "Support Gallery"},
    "recall.gender_lbl": {
        "zh": "事件鉴赏主角性别 [需要Mod: EventGalleryControl]：",
        "ja": "イベント回想 主人公性別 [Mod: EventGalleryControl]：",
        "en": "Event Gallery Protagonist Gender [Mod: EventGalleryControl]:",
    },
    "recall.gender_save": {"zh": "跟随存档", "ja": "セーブ準拠", "en": "Follow Save"},
    "recall.gender_male": {"zh": "强制男主", "ja": "男性固定", "en": "Force Male"},
    "recall.gender_female": {"zh": "强制女主", "ja": "女性固定", "en": "Force Female"},
    "recall.part3_btn": {
        "zh": "第三部剧情细节 [需要Mod]...",
        "ja": "第3部イベント詳細 [Mod必須]...",
        "en": "Part 3 Event Flags [Mod]...",
    },
    "recall.no_dll": {
        "zh": "未加载 Hook DLL（需在启动器启用并 Build）",
        "ja": "Hook DLL 未読込（ランチャーで有効化＆Buildが必要）",
        "en": "Hook DLL not loaded (Enable in launcher & Build)",
    },
    "recall.ov_suffix": {"zh": " | 覆盖{cnt}项", "ja": " | 上書{cnt}件", "en": " | {cnt} overrides"},
    "recall.active": {
        "zh": "Hook 已生效（回放中{suffix}）",
        "ja": "Hook 有効（再生中{suffix}）",
        "en": "Hook Active (Playing{suffix})",
    },
    "recall.ready": {
        "zh": "Hook 已就绪（待机{suffix}）",
        "ja": "Hook 待機中（準備完了{suffix}）",
        "en": "Hook Ready (Idle{suffix})",
    },

    # Messageboxes & dialogs
    "dlg.notice": {"zh": "提示", "ja": "通知", "en": "Notice"},
    "dlg.error": {"zh": "错误", "ja": "エラー", "en": "Error"},
    "dlg.done": {"zh": "完成", "ja": "完了", "en": "Done"},
    "dlg.not_connected": {"zh": "未连接", "ja": "未接続", "en": "Not Connected"},
    "dlg.not_ready": {"zh": "未就绪", "ja": "準備未完了", "en": "Not Ready"},
    "dlg.no_hook_dll": {"zh": "未加载 Hook DLL", "ja": "Hook DLL 未読込", "en": "Hook DLL Not Loaded"},
    "dlg.no_mod_dll": {"zh": "未加载 Mod DLL", "ja": "Mod DLL 未読込", "en": "Mod DLL Not Loaded"},
    "dlg.dll_too_old": {"zh": "DLL 版本过旧", "ja": "DLL バージョンが古い", "en": "DLL Version Too Old"},
    "dlg.no_data": {"zh": "未找到数据", "ja": "データが見つかりません", "en": "Data Not Found"},
    "dlg.confirm_restore": {"zh": "确认还原", "ja": "復元の確認", "en": "Confirm Restore"},
    "dlg.unlock_done": {"zh": "解锁完成", "ja": "解放完了", "en": "Unlock Complete"},
    "dlg.invalid_input": {"zh": "输入无效", "ja": "入力エラー", "en": "Invalid Input"},

    "msg.no_proc_or_date": {
        "zh": "未检测到运行中的 fefw.exe 或尚未加载大地图日期。",
        "ja": "実行中の fefw.exe が見つからないか、マップ日時が読み込まれていません。",
        "en": "fefw.exe is not running or world map date is not loaded yet.",
    },
    "msg.write_date_fail": {
        "zh": "写入当前日期失败。",
        "ja": "現在日時の書き込みに失敗しました。",
        "en": "Failed to write current date.",
    },
    "msg.no_proc_or_save_date": {
        "zh": "未检测到运行中的 fefw.exe 或尚未加载存档日期。",
        "ja": "実行中の fefw.exe が見つからないか、セーブ日時が読み込まれていません。",
        "en": "fefw.exe is not running or save date is not loaded yet.",
    },
    "msg.invalid_cur_date": {
        "zh": "当前日期格式无效，无法计算偏移：{e}",
        "ja": "現在日時の形式が無効です：{e}",
        "en": "Invalid current date format: {e}",
    },
    "msg.invalid_date_nums": {
        "zh": "请输入合法的年月日时分秒整数。",
        "ja": "有効な年月日時分秒の整数を入力してください。",
        "en": "Please enter valid integers for year, month, day, hour, minute, and second.",
    },
    "msg.no_fefw": {
        "zh": "未检测到 fefw.exe，请先启动游戏。",
        "ja": "fefw.exe が見つかりません。先にゲームを起動してください。",
        "en": "fefw.exe not detected. Please launch the game first.",
    },
    "msg.param_not_ready": {
        "zh": "变量表尚未加载，请先进入游戏加载存档后再试。",
        "ja": "変数テーブルが未読込です。ゲーム内でセーブデータを読み込んでください。",
        "en": "Parameter table not loaded yet. Please load a save in-game first.",
    },
    "msg.param_empty": {
        "zh": "变量表为空，请先加载存档后再试。",
        "ja": "変数テーブルが空です。先にセーブデータを読み込んでください。",
        "en": "Parameter table is empty. Please load a save first.",
    },
    "msg.recall_summary": {
        "zh": "{title}处理完成（共 {total} 项）：\n- 本次新解锁：{new} 个标签\n- 原已解锁：{old} 个标签",
        "ja": "{title}の処理が完了しました（全 {total} 件）：\n- 新規解放：{new} 個\n- 解放済み：{old} 個",
        "en": "{title} completed ({total} total):\n- Newly unlocked: {new}\n- Already unlocked: {old}",
    },
    "msg.recall_missing": {
        "zh": "\n- 未在变量表找到：{missing} 个",
        "ja": "\n- 変数テーブル未検出：{missing} 個",
        "en": "\n- Not found in table: {missing}",
    },
    "msg.recall_save_tip": {
        "zh": "\n\n提示：在游戏内保存一次存档即可持久生效。",
        "ja": "\n\nヒント：ゲーム内で一度セーブすると永続化されます。",
        "en": "\n\nTip: Save your game once in-game to make changes permanent.",
    },
    "msg.missing_hook_dll_spawn": {
        "zh": "未检测到 fefw_trainer_mods.dll。\n请先关闭游戏，在启动器启用「FefwTrainerMods」并重新 Build 一次后启动游戏。\n\n提示：如果不想现在重启游戏，可先勾选上方「大地图刃鸣无消耗 & 100%刷怪」，在游戏大地图里无限免费使用刃鸣刷遭遇战。",
        "ja": "fefw_trainer_mods.dll が検出されません。\nゲームを終了し、ランチャーで「FefwTrainerMods」を有効にして再 Build してから起動してください。\n\nヒント：再起動せずに試す場合は、上の「刃鳴り消費なし & 敵出現率100%」を有効にしてください。",
        "en": "fefw_trainer_mods.dll was not detected.\nPlease close the game, enable 'FefwTrainerMods' in the launcher, Build, and relaunch.\n\nTip: Without restarting, you can check 'Free Map Resonance & 100% Spawn' above to spawn encounters for free.",
    },
    "msg.missing_hook_dll": {
        "zh": "未检测到 fefw_trainer_mods.dll。\n请先关闭游戏，在启动器启用「FefwTrainerMods」并重新 Build 一次后启动游戏。",
        "ja": "fefw_trainer_mods.dll が検出されません。\nゲームを終了し、ランチャーで「FefwTrainerMods」を有効にして再 Build してから起動してください。",
        "en": "fefw_trainer_mods.dll was not detected.\nPlease close the game, enable 'FefwTrainerMods' in the launcher, Build, and relaunch.",
    },
    "msg.dll_old_clear": {
        "zh": "当前加载的 fefw_trainer_mods.dll 不支持消除遭遇战功能。\n请关闭游戏并重启启动器以加载最新编译的 Mod DLL。",
        "ja": "現在の fefw_trainer_mods.dll は遭遇戦消去に対応していません。\nゲームを終了し、最新の Mod DLL をビルドして再起動してください。",
        "en": "The loaded fefw_trainer_mods.dll does not support clearing encounters.\nPlease close the game and rebuild the latest Mod DLL.",
    },
    "msg.missing_lu_dll": {
        "zh": "未检测到 fefw_trainer_mods.dll（缺少 g_level_up_ctrl）。\n请确认已启用 FefwTrainerMods 并在 EmblemWeave 中重新 Build 游戏。",
        "ja": "fefw_trainer_mods.dll（g_level_up_ctrl）が検出されません。\nFefwTrainerMods を有効にして再 Build されているか確認してください。",
        "en": "fefw_trainer_mods.dll (g_level_up_ctrl) was not detected.\nPlease ensure FefwTrainerMods is enabled and rebuilt.",
    },
    "msg.proc_disconnected": {"zh": "游戏进程未连接。", "ja": "ゲームプロセス未接続。", "en": "Game process not attached."},
    "msg.global_not_loaded": {
        "zh": "尚未读取到全局数据，请先加载存档。",
        "ja": "グローバルデータが未読込です。先にセーブデータを読み込んでください。",
        "en": "Global data not loaded yet. Please load a save first.",
    },
    "msg.write_gold_fail": {"zh": "写入金钱失败。", "ja": "所持金の書き込みに失敗しました。", "en": "Failed to write gold."},
    "msg.read_gold_fail": {
        "zh": "当前未连接到存档或读取金钱失败。",
        "ja": "セーブデータ未接続、または所持金の読込に失敗しました。",
        "en": "Not attached to save data or failed to read gold.",
    },
    "msg.invalid_gold": {"zh": "无效的金钱数值: {raw}", "ja": "無効な所持金です: {raw}", "en": "Invalid gold value: {raw}"},
    "msg.write_honor_fail": {"zh": "写入名声值失败。", "ja": "名声値の書き込みに失敗しました。", "en": "Failed to write honor."},
    "msg.read_honor_fail": {
        "zh": "当前未连接到存档或读取名声值失败。",
        "ja": "セーブデータ未接続、または名声値の読込に失敗しました。",
        "en": "Not attached to save data or failed to read honor.",
    },
    "msg.invalid_honor": {"zh": "无效的名声数值: {raw}", "ja": "無効な名声値です: {raw}", "en": "Invalid honor value: {raw}"},
    "msg.write_fragment_fail": {"zh": "写入因果碎片失败。", "ja": "因果の欠片の書き込みに失敗しました。", "en": "Failed to write karma shards."},
    "msg.read_fragment_fail": {
        "zh": "当前未连接到存档或读取因果碎片失败。",
        "ja": "セーブデータ未接続、または因果の欠片の読込に失敗しました。",
        "en": "Not attached to save data or failed to read karma shards.",
    },
    "msg.invalid_fragment": {"zh": "无效的因果碎片数值: {raw}", "ja": "無効な因果の欠片数です: {raw}", "en": "Invalid karma shards value: {raw}"},
    "msg.refreshed_actions": {
        "zh": "已刷新 {n} 名我方出战角色的行动状态。",
        "ja": "自軍出撃ユニット {n} 人の行動状態を回復しました。",
        "en": "Refreshed action state for {n} deployed player unit(s).",
    },
    "msg.boosted_all": {
        "zh": "已为 {n} 名我方角色全属性 +10（上限 99）。",
        "ja": "自軍 {n} 人の全能力を +10（上限99）しました。",
        "en": "Boosted all stats by +10 (cap 99) for {n} player unit(s).",
    },
    "msg.confirm_restore_all": {
        "zh": "将按各角色【当前等级】与【当前职业+个人成长率】的正常期望值重算能力，清除修改器和加点道具的额外属性。\n\n确定要还原所有我方角色吗？",
        "ja": "各ユニットの【現在Lv】と【現在兵種+個人成長率】の期待値で能力を再計算し、チートやドーピングによる増加分をリセットします。\n\n自軍全員を元に戻しますか？",
        "en": "Recalculate stats from each unit's current level and class/personal growth rates, removing trainer and stat-booster bonuses.\n\nRestore all player units?",
    },
    "msg.restored_all": {
        "zh": "已将 {n} 名我方角色还原为当前等级的正常期望能力。",
        "ja": "自軍 {n} 人の能力を現在レベルの正常な期待値に戻しました。",
        "en": "Restored normal expected stats for {n} player unit(s).",
    },
    "msg.maxed_mastery": {
        "zh": "已将 {n} 名我方角色的武器/魔法/兵种熟练度拉满（2560）。",
        "ja": "自軍 {n} 人の武器・魔法・兵種熟練度を最大（2560）にしました。",
        "en": "Maxed weapon/magic/class mastery (2560) for {n} player unit(s).",
    },
    "msg.maxed_one_mastery": {
        "zh": "已将该角色的全武器/魔法熟练度与全兵种熟练度拉满。",
        "ja": "このユニットの全武器・魔法熟練度と全兵種熟練度を最大にしました。",
        "en": "Maxed all weapon/magic and class mastery for this unit.",
    },
    "msg.set_exp99": {
        "zh": "已将 {n} 名我方角色 EXP 设为 99。",
        "ja": "自軍 {n} 人の経験値を 99 に設定しました。",
        "en": "Set EXP to 99 for {n} player unit(s).",
    },
    "msg.confirm_restore_one": {
        "zh": "将按该角色【当前等级】与【当前职业+个人成长率】的正常期望值重算能力，清除修改器和加点道具的额外属性。\n\n确定要还原吗？",
        "ja": "このユニットの【現在Lv】と【現在兵種+個人成長率】の期待値で能力を再計算し、チートやドーピングによる増加分をリセットします。\n\n元に戻しますか？",
        "en": "Recalculate stats from this unit's current level and class/personal growth rates, removing trainer and stat-booster bonuses.\n\nRestore this unit?",
    },
    "msg.restored_one": {
        "zh": "已将该角色还原为当前等级的正常期望能力。",
        "ja": "このユニットの能力を現在レベルの正常な期待値に戻しました。",
        "en": "Restored normal expected stats for this unit.",
    },

    # Part 3 Recall window
    "p3.no_recall_bin": {
        "zh": "未能读取 GameData/Recall.bin，请确认 romfs 路径。",
        "ja": "GameData/Recall.bin を読み込めませんでした。romfs パスを確認してください。",
        "en": "Failed to read GameData/Recall.bin. Please check your romfs path.",
    },
    "p3.title": {
        "zh": "第三部事件鉴赏细节控制",
        "ja": "第3部イベント回想 詳細制御",
        "en": "Part 3 Event Gallery Flag Control",
    },
    "p3.select_left": {
        "zh": "请选择左侧第三部事件",
        "ja": "左側から第3部イベントを選択してください",
        "en": "Select a Part 3 event on the left",
    },
    "p3.no_flags": {
        "zh": "该条目没有可切换的保存/条件旗标。",
        "ja": "この項目には切り替え可能なフラグがありません。",
        "en": "No toggleable flags for this entry.",
    },
    "p3.flag_default": {"zh": "默认", "ja": "既定", "en": "Default"},
    "p3.flag_on": {"zh": "开启", "ja": "ON", "en": "On"},
    "p3.flag_off": {"zh": "关闭", "ja": "OFF", "en": "Off"},
    "p3.all_on": {"zh": "本页全开启", "ja": "この頁すべてON", "en": "All On (Page)"},
    "p3.all_default": {"zh": "本页全默认", "ja": "この頁すべて既定", "en": "All Default (Page)"},
    "p3.clear_all": {"zh": "清空全部覆盖", "ja": "全上書をクリア", "en": "Clear All Overrides"},

    # Support editor window
    "sup.select_unit_first": {
        "zh": "请先在上方单位列表中选择一个同伴。",
        "ja": "先に上のユニット一覧から味方を選択してください。",
        "en": "Please select an ally unit from the list above first.",
    },
    "sup.title": {
        "zh": "支援值编辑（单个 / 批量）",
        "ja": "支援値編集（個別 / 一括）",
        "en": "Support Editor (Single / Batch)",
    },
    "sup.no_change": {"zh": "不修改", "ja": "変更しない", "en": "No Change"},
    "sup.cur_unit_empty": {"zh": "当前同伴: -", "ja": "対象キャラ: -", "en": "Current Unit: -"},
    "sup.cur_unit_val": {"zh": "当前同伴: {name}", "ja": "対象キャラ: {name}", "en": "Current Unit: {name}"},
    "sup.follow_main": {"zh": "跟随主界面选中单位", "ja": "メイン画面の選択に連動", "en": "Follow Main Selection"},
    "sup.search_partner": {"zh": "搜索对方同伴:", "ja": "相手を検索:", "en": "Search Partner:"},
    "sup.only_party": {"zh": "仅显示当前在队同伴", "ja": "現在の自軍メンバーのみ", "en": "Party Members Only"},
    "sup.refresh": {"zh": "刷新", "ja": "更新", "en": "Refresh"},
    "sup.col_partner": {"zh": "对方同伴", "ja": "相手", "en": "Partner"},
    "sup.col_status": {"zh": "状态", "ja": "状態", "en": "Status"},
    "sup.col_affinity": {"zh": "相性", "ja": "相性", "en": "Affinity"},
    "sup.col_rank": {"zh": "支援等级", "ja": "支援ランク", "en": "Rank"},
    "sup.col_score": {"zh": "当前支援值", "ja": "現在支援値", "en": "Score"},
    "sup.edit_box": {
        "zh": "设置支援值（支持单选、Ctrl/Shift多选、或批量设置全部）",
        "ja": "支援値設定（単体・Ctrl/Shift複数選択・全件一括対応）",
        "en": "Edit Support (Single, Ctrl/Shift Multi-Select, or Batch All)",
    },
    "sup.score_lbl": {"zh": "支援值 (0~65535):", "ja": "支援値 (0~65535):", "en": "Score (0~65535):"},
    "sup.rank_lbl": {"zh": "支援等级:", "ja": "支援ランク:", "en": "Rank:"},
    "sup.apply_sel": {"zh": "设置选中", "ja": "選択に適用", "en": "Apply Selected"},
    "sup.apply_all": {"zh": "批量设置全部", "ja": "全件に一括適用", "en": "Apply All"},
    "sup.quick_lbl": {"zh": "快捷操作(选中):", "ja": "クイック操作(選択):", "en": "Quick Presets (Selected):"},
    "sup.clear_zero": {"zh": "清零 (0)", "ja": "リセット (0)", "en": "Zero (0)"},
    "sup.sel_all": {"zh": "全选列表", "ja": "すべて選択", "en": "Select All"},
    "sup.desel": {"zh": "取消选择", "ja": "選択解除", "en": "Deselect"},
    "sup.tip_default": {
        "zh": "提示: 单击选择单个同伴，Ctrl/Shift 多选，双击可读取该行支援值。",
        "ja": "ヒント: クリックで選択、Ctrl/Shiftで複数選択、ダブルクリックで値を読み込みます。",
        "en": "Tip: Click to select, Ctrl/Shift to multi-select, double-click a row to load its values.",
    },
    "sup.loaded_cnt": {
        "zh": "共读取到 {total} 条支援关系（当前显示 {vis} 条）。",
        "ja": "{total} 件の支援関係を読み込みました（表示中 {vis} 件）。",
        "en": "Loaded {total} support entries ({vis} shown).",
    },
    "sup.invalid_score": {
        "zh": "请输入 0 到 65535 之间的整数作为支援值。",
        "ja": "支援値には 0〜65535 の整数を入力してください。",
        "en": "Please enter an integer between 0 and 65535 for support score.",
    },
    "sup.no_entries": {"zh": "没有可修改的同伴条目。", "ja": "変更可能な項目がありません。", "en": "No editable entries."},
    "sup.updated_cnt": {
        "zh": "已成功更新 {cnt} 名同伴的支援值 (支援值={score}{rank_msg})。",
        "ja": "{cnt} 人の支援値を更新しました (支援値={score}{rank_msg})。",
        "en": "Updated support for {cnt} partner(s) (Score={score}{rank_msg}).",
    },
    "sup.rank_msg": {"zh": "，等级={rank}", "ja": "、ランク={rank}", "en": ", Rank={rank}"},
    "sup.select_or_all": {
        "zh": "请先在列表中选择至少一个同伴，或点击「批量设置全部」。",
        "ja": "リストから1人以上選択するか、「全件に一括適用」を押してください。",
        "en": "Select at least one partner in the list, or click 'Apply All'.",
    },
    "sup.select_one": {
        "zh": "请先在列表中选择至少一个同伴。",
        "ja": "リストから少なくとも1人選択してください。",
        "en": "Please select at least one partner in the list.",
    },
    "sup.err_no_unit": {"zh": "未选中单位", "ja": "ユニット未選択", "en": "No unit selected"},
    "sup.err_no_person": {"zh": "该单位无角色数据", "ja": "キャラクターデータがありません", "en": "Unit has no character data"},
    "sup.err_no_data": {
        "zh": "未读取到支援数据（请先加载存档进入游戏）",
        "ja": "支援データ未読込（先にセーブデータを読み込んでください）",
        "en": "Support data not loaded (please load a save in-game first)",
    },
    "sup.err_empty": {"zh": "当前支援表为空", "ja": "支援テーブルが空です", "en": "Support table is empty"},
    "sup.err_bad_size": {
        "zh": "支援表大小异常 ({size})",
        "ja": "支援テーブルサイズ異常 ({size})",
        "en": "Invalid support table size ({size})",
    },
    "sup.err_read_fail": {
        "zh": "读取支援表内存失败",
        "ja": "支援テーブルのメモリ読込に失敗しました",
        "en": "Failed to read support table memory",
    },
    "sup.not_in_party": {"zh": "未在队", "ja": "未加入", "en": "Not in Party"},

    # Mount Bond Editor Window
    "mb.title": {
        "zh": "坐骑好感度编辑 (友好LV / 实时内存修改)",
        "ja": "騎乗動物 友好度編集 (リアルタイムメモリ編集)",
        "en": "Mount Bond Editor (Live Memory)",
    },
    "mb.search": {"zh": "搜索坐骑 / 角色:", "ja": "騎乗/キャラ検索:", "en": "Search Mount / Unit:"},
    "mb.only_with_records": {"zh": "仅显示已有好感记录", "ja": "友好度記録ありのみ表示", "en": "With Bond Records Only"},
    "mb.follow_unit": {"zh": "仅看主界面选中角色", "ja": "メイン選択キャラのみ", "en": "Selected Unit Only"},
    "mb.refresh": {"zh": "刷新", "ja": "更新", "en": "Refresh"},
    "mb.col_slot": {"zh": "槽位", "ja": "枠", "en": "Slot"},
    "mb.col_mount": {"zh": "坐骑名称", "ja": "騎乗動物", "en": "Mount"},
    "mb.col_equipped": {"zh": "当前配属", "ja": "現在の配属", "en": "Equipped By"},
    "mb.col_unit": {"zh": "好感对象", "ja": "対象キャラ", "en": "Bond Unit"},
    "mb.col_lv": {"zh": "友好LV", "ja": "友好LV", "en": "Bond Lv"},
    "mb.col_exp": {"zh": "好感经验", "ja": "友好EXP", "en": "Bond EXP"},
    "mb.edit_box": {
        "zh": "修改坐骑好感度 (友好LV阈值: Lv1=0 / Lv2=20 / Lv3=50 / Lv4=90 / Lv5=140)",
        "ja": "騎乗友好度編集 (友好LV閾値: Lv1=0 / Lv2=20 / Lv3=50 / Lv4=90 / Lv5=140)",
        "en": "Edit Mount Bond (Lv Thresholds: Lv1=0 / Lv2=20 / Lv3=50 / Lv4=90 / Lv5=140)",
    },
    "mb.exp_lbl": {"zh": "好感经验 (0~9999):", "ja": "友好EXP (0~9999):", "en": "Bond EXP (0~9999):"},
    "mb.apply_sel": {"zh": "设置选中", "ja": "選択に適用", "en": "Apply Selected"},
    "mb.apply_all": {"zh": "批量设置可编辑项", "ja": "編集可能項目に一括適用", "en": "Apply All Editable"},
    "mb.quick_lbl": {"zh": "快捷预设(选中):", "ja": "クイック設定(選択):", "en": "Quick Presets (Selected):"},
    "mb.sel_all": {"zh": "全选列表", "ja": "すべて選択", "en": "Select All"},
    "mb.desel": {"zh": "取消选择", "ja": "選択解除", "en": "Deselect"},
    "mb.tip_default": {
        "zh": "提示：至少要用目标角色在厩舍喂食坐骑 1 次（或骑乘出战 1 次）生成好感记录后，才能编辑该角色与坐骑的好感度。",
        "ja": "ヒント：対象キャラで厩舎の餌やり（または出撃騎乗）を最低1回行って友好度記録を生成してから編集してください。",
        "en": "Tip: Feed the mount at least once with the target unit in the Stable (or ride once in battle) to create a bond record before editing.",
    },
    "mb.loaded_cnt": {
        "zh": "已读取 {total} 条坐骑/好感记录（当前显示 {vis} 条，可编辑 {edit} 条）。",
        "ja": "{total} 件の騎乗/友好度記録を読み込みました（表示 {vis} 件、編集可 {edit} 件）。",
        "en": "Loaded {total} mount/bond entries ({vis} visible, {edit} editable).",
    },
    "mb.invalid_exp": {
        "zh": "好感经验必须为 0 ~ 9999 的整数。",
        "ja": "友好EXPは 0 ~ 9999 の整数で入力してください。",
        "en": "Bond EXP must be an integer between 0 and 9999.",
    },
    "mb.no_editable": {
        "zh": "没有可编辑的好感记录，请先在厩舍用对应角色喂食坐骑至少 1 次。",
        "ja": "編集可能な友好度記録がありません。先に対象キャラで厩舎の餌やりを1回行ってください。",
        "en": "No editable bond records. Feed the mount at least once with the unit in the Stable first.",
    },
    "mb.updated_cnt": {
        "zh": "已更新 {cnt} 条坐骑好感记录为 EXP={exp} (友好LV {lv})。",
        "ja": "{cnt} 件の騎乗友好度を EXP={exp} (友好LV {lv}) に更新しました。",
        "en": "Updated {cnt} mount bond record(s) to EXP={exp} (Bond Lv {lv}).",
    },
    "mb.select_one": {
        "zh": "请先选择至少一条已有好感记录的条目（无记录的坐骑需先用角色喂食 1 次）。",
        "ja": "一覧から友好度記録のある項目を1つ以上選択してください（未記録の場合は先に餌やりを1回行ってください）。",
        "en": "Select at least one entry with a bond record first (feed once with the unit if no record exists).",
    },
    "mb.no_record": {
        "zh": "(无记录 - 请先用角色喂食1次)",
        "ja": "(記録なし - 先に餌やり1回必要)",
        "en": "(No Record - Feed Once First)",
    },
    "mb.unequipped": {"zh": "-", "ja": "-", "en": "-"},
    "mb.err_no_pool": {
        "zh": "未读取到坐骑池数据（请确认已加载存档）。",
        "ja": "騎乗プールを読み込めませんでした（セーブデータ読込を確認）。",
        "en": "Failed to read mount pool (ensure a save is loaded).",
    },

    # Recruit Ally Window
    "rec.title": {
        "zh": "任意队友加入 / 离队 [需要 Mod: FefwTrainerMods]",
        "ja": "任意仲間加入 / 離脱 [Mod: FefwTrainerMods]",
        "en": "Recruit / Dismiss Any Ally [Mod: FefwTrainerMods]",
    },
    "rec.tip": {
        "zh": "提示：选择任意角色后点击「立即加入」或「踢出队伍（离队）」，然后切回游戏主窗口才会生效（恢复备份期间请勿关闭本窗口）。离队时会自动备份等级、兵种、能力、熟练度与装备，再次加入时自动恢复。",
        "ja": "ヒント：任意のキャラを選択して「今すぐ加入」または「離脱させる」を押した後、ゲーム本編ウィンドウへ切り替えると反映されます（復元完了までこのウィンドウを閉じないでください）。離脱時にLv・兵種・能力・熟練度・装備を自動バックアップし、再加入時に復元します。",
        "en": "Tip: Select any character, click 'Recruit Now' or 'Leave Party', then switch back to the game window for it to take effect (keep this window open until restore completes). Level, class, stats, mastery & items are backed up on leave and restored on re-recruit.",
    },
    "rec.search": {"zh": "搜索 (名称 / PID / 兵种):", "ja": "検索 (名前 / PID / 兵種):", "en": "Search (Name / PID / Class):"},
    "rec.only_playable": {"zh": "仅显示主要队友 (41名)", "ja": "主要仲間のみ表示 (41名)", "en": "Playable Allies Only (41)"},
    "rec.show_notice": {"zh": "显示入队弹窗", "ja": "加入通知を表示", "en": "Show Join Popup"},
    "rec.refresh": {"zh": "刷新状态", "ja": "状態更新", "en": "Refresh"},
    "rec.col_name": {"zh": "角色名", "ja": "キャラ名", "en": "Name"},
    "rec.col_pid": {"zh": "PID", "ja": "PID", "en": "PID"},
    "rec.col_job": {"zh": "初始兵种", "ja": "初期兵種", "en": "Base Class"},
    "rec.col_status": {"zh": "当前状态", "ja": "状態", "en": "Status"},
    "rec.join_btn": {"zh": "立即加入", "ja": "今すぐ加入", "en": "Recruit Now"},
    "rec.leave_btn": {"zh": "踢出队伍 (离队)", "ja": "離脱させる", "en": "Leave Party"},
    "rec.in_party": {"zh": "已在队中", "ja": "加入済み", "en": "In Party"},
    "rec.in_party_deployed": {"zh": "已在队 (出战)", "ja": "加入済 (出撃中)", "en": "In Party (Deployed)"},
    "rec.leave_deployed_blocked": {
        "zh": "{name} 当前处于出战/编队状态，直接离队会导致进入大地图闪退。\n请先在游戏内将其从出战编队中撤下（移至替补/营地），再点击离队。",
        "ja": "{name} は現在出撃・編成中のため、そのまま離脱させるとワールドマップ移行時にクラッシュします。\n先にゲーム内で編成から外してから離脱させてください。",
        "en": "{name} is currently deployed in the active formation. Dismissing a deployed unit may crash when entering the World Map.\nPlease remove them from the active formation in-game first, then try again.",
    },
    "rec.status_deployed_block": {
        "zh": "{name} 处于出战编队中，请先在游戏内撤下后再离队",
        "ja": "{name} は出撃編成中のため、先にゲーム内で外してください",
        "en": "{name} is in active formation; undeploy in-game before dismissing",
    },
    "rec.status_idle": {"zh": "就绪", "ja": "待機中", "en": "Ready"},
    "rec.status_sending": {"zh": "正在请求加入: {name}（请切回游戏主窗口生效）...", "ja": "加入リクエスト送信中: {name}（ゲーム画面へ切り替えてください）...", "en": "Requesting recruit: {name} (switch to game window)..."},
    "rec.status_leaving": {"zh": "正在请求离队: {name}（请切回游戏主窗口生效）...", "ja": "離脱リクエスト送信中: {name}（ゲーム画面へ切り替えてください）...", "en": "Requesting leave: {name} (switch to game window)..."},
    "rec.status_ok": {"zh": "已加入队伍: {name}", "ja": "自軍に加入しました: {name}", "en": "Recruited: {name}"},
    "rec.status_ok_restored": {"zh": "已加入队伍并恢复备份属性: {name}", "ja": "自軍に加入しバックアップを復元しました: {name}", "en": "Recruited & restored backup: {name}"},
    "rec.status_left": {"zh": "已离队 (属性已备份): {name}", "ja": "離脱しました (能力バックアップ済): {name}", "en": "Dismissed (stats backed up): {name}"},
    "rec.not_in_party_backup": {"zh": "未在队 (有备份)", "ja": "未加入 (控え有)", "en": "Not in Party (Backed up)"},
    "rec.status_already": {"zh": "{name} 已在我方队伍中", "ja": "{name} は既に自軍にいます", "en": "{name} is already in your party"},
    "rec.status_not_in_party": {"zh": "{name} 当前不在我方队伍中", "ja": "{name} は現在自軍にいません", "en": "{name} is not in your party"},
    "rec.status_not_ready": {
        "zh": "游戏尚未进入可加入状态（请先加载存档进入大地图或营地）",
        "ja": "ゲームが加入可能な状態ではありません（セーブデータをロードしてください）",
        "en": "Game is not ready (load a save into World Map or Camp first)",
    },
    "rec.status_no_pid": {"zh": "未在游戏 PersonFile 中找到 PID: {pid}", "ja": "ゲーム内の PersonFile に PID が見つかりません: {pid}", "en": "PID not found in game PersonFile: {pid}"},
    "rec.status_timeout": {
        "zh": "等待游戏响应中：请切回游戏主窗口使其生效（若仍无反应，请确认已加载最新 fefw_trainer_mods.dll）",
        "ja": "ゲーム応答待ち：ゲーム本編ウィンドウへ切り替えてください（反応しない場合は最新の fefw_trainer_mods.dll を確認してください）",
        "en": "Waiting for game: switch back to the game window (or ensure latest fefw_trainer_mods.dll is loaded).",
    },
    "rec.need_dll": {
        "zh": "未检测到支持任意队友加入的 fefw_trainer_mods.dll（缺少 g_unit_recruit_ctrl）。\n请先关闭游戏，更新 mods\\FefwTrainerMods\\exefs\\fefw_trainer_mods.dll 后重启游戏。",
        "ja": "任意仲間加入に対応した fefw_trainer_mods.dll（g_unit_recruit_ctrl）が検出されません。\nゲームを終了し、最新の fefw_trainer_mods.dll に更新して再起動してください。",
        "en": "fefw_trainer_mods.dll with Recruit Ally support (g_unit_recruit_ctrl) was not detected.\nPlease close the game, update mods\\FefwTrainerMods\\exefs\\fefw_trainer_mods.dll, and relaunch.",
    },
    "rec.select_first": {"zh": "请先在列表中选择要加入的角色", "ja": "リストから加入させるキャラを選択してください", "en": "Please select a character from the list first."},

    # Custom Encounter Panel
    "ce.win_title": {
        "zh": "FEFW 自定义遭遇战 - 外部选敌菜单",
        "ja": "FEFW カスタム遭遇戦 - 外部敵選択メニュー",
        "en": "FEFW Custom Encounter - Enemy Selector",
    },
    "ce.not_attached": {"zh": "未连接游戏", "ja": "ゲーム未接続", "en": "Not Attached"},
    "ce.attach_refresh": {"zh": "连接 / 刷新状态", "ja": "接続 / 状態更新", "en": "Attach / Refresh"},
    "ce.ctrl_frame": {
        "zh": "遭遇战控制 [需要Mod: CustomEncounter]",
        "ja": "遭遇戦制御 [Mod: CustomEncounter]",
        "en": "Encounter Control [Mod: CustomEncounter]",
    },
    "ce.trace_log": {"zh": "记录日志 (fefw.log)", "ja": "ログ記録 (fefw.log)", "en": "Write Log (fefw.log)"},
    "ce.mode_all": {"zh": "替换全部敌军", "ja": "全敵軍を置換", "en": "Replace All Enemies"},
    "ce.mode_first": {"zh": "仅替换第1个敌军", "ja": "最初の1体のみ置換", "en": "Replace 1st Enemy Only"},
    "ce.level_lbl": {"zh": "等级(0=沿用原级):", "ja": "Lv(0=元レベル維持):", "en": "Level (0=Keep Orig.):"},
    "ce.no_sel": {"zh": "当前未选择敌人", "ja": "敵が未選択です", "en": "No enemy selected"},
    "ce.apply_enable": {"zh": "应用并启用", "ja": "適用して有効化", "en": "Apply & Enable"},
    "ce.disable_restore": {"zh": "停用(恢复原版)", "ja": "無効化(元に戻す)", "en": "Disable (Restore)"},
    "ce.search_lbl": {
        "zh": "搜索角色/敌人 (名称 / PID / 兵种):",
        "ja": "キャラ/敵検索 (名前 / PID / 兵種):",
        "en": "Search (Name / PID / Class):",
    },
    "ce.lang_lbl": {"zh": "语言:", "ja": "言語:", "en": "Lang:"},
    "ce.click_to_load": {"zh": "点击标签页加载...", "ja": "タブを開いて読込...", "en": "Click tab to load..."},
    "ce.loading_data": {"zh": "正在加载角色与装备...", "ja": "キャラと装備を読込中...", "en": "Loading characters & gear..."},
    "ce.count_all": {"zh": "共 {total} 项", "ja": "全 {total} 件", "en": "{total} total"},
    "ce.count_match": {"zh": "匹配 {matched} / {total} 项", "ja": "{matched} / {total} 件一致", "en": "{matched} / {total} matched"},
    "ce.col_name": {"zh": "名称", "ja": "名前", "en": "Name"},
    "ce.col_job": {"zh": "默认兵种", "ja": "兵種", "en": "Class"},
    "ce.col_equip": {"zh": "剧情原配装备(自动携带)", "ja": "初期装備(自動装備)", "en": "Default Gear"},
    "ce.equip_fmt": {"zh": " | 装备: {eq}", "ja": " | 装備: {eq}", "en": " | Gear: {eq}"},
    "ce.equip_default": {"zh": " | (使用角色默认装备)", "ja": " | (キャラ標準装備)", "en": " | (Default Gear)"},
    "ce.selected_fmt": {"zh": "已选敌人: {name}{eq}", "ja": "選択中の敵: {name}{eq}", "en": "Selected: {name}{eq}"},
    "ce.status_idle": {"zh": "空闲", "ja": "待機中", "en": "Idle"},
    "ce.status_full": {"zh": "完整替换(职业/数值/装备)", "ja": "完全置換(兵種/能力/装備)", "en": "Full Replace (Class/Stats/Gear)"},
    "ce.status_no_pid": {"zh": "未找到PID", "ja": "PID未検出", "en": "PID Not Found"},
    "ce.status_char_only": {"zh": "仅替换角色", "ja": "キャラのみ置換", "en": "Character Only"},
    "ce.state_on": {"zh": "已启用", "ja": "有効", "en": "Enabled"},
    "ce.state_off": {"zh": "未启用", "ja": "無効", "en": "Disabled"},
    "ce.stats_fmt": {
        "zh": "{state} | 已替换: {cnt} 次 | 状态: {st}",
        "ja": "{state} | 置換回数: {cnt} | 状態: {st}",
        "en": "{state} | Replaced: {cnt} | Status: {st}",
    },
    "ce.no_mod_dll": {
        "zh": "未加载 fefw_trainer_mods.dll",
        "ja": "fefw_trainer_mods.dll 未読込",
        "en": "fefw_trainer_mods.dll not loaded",
    },
    "ce.select_enemy_first": {
        "zh": "请先在列表中选择一个敌人",
        "ja": "先にリストから敵を選択してください",
        "en": "Please select an enemy from the list first.",
    },
    "ce.eq_cnt": {"zh": ", 原配装备={cnt}件", "ja": ", 初期装備={cnt}個", "en": ", gear={cnt}"},
    "ce.enabled_msg": {
        "zh": "已启用替换: lv={lv}, target={pid}{eq_info}",
        "ja": "置換を有効化: lv={lv}, target={pid}{eq_info}",
        "en": "Enabled replacement: lv={lv}, target={pid}{eq_info}",
    },
    "ce.enabled_short": {"zh": "已启用替换", "ja": "置換有効", "en": "Enabled"},
    "ce.disabled_msg": {
        "zh": "已停用自定义敌人替换（已恢复原版）",
        "ja": "カスタム敵置換を無効化しました（元に戻しました）",
        "en": "Disabled custom enemy replacement (restored).",
    },
    "ce.disabled_short": {"zh": "已停用", "ja": "無効化", "en": "Disabled"},
    "ce.write_fail_msg": {
        "zh": "写入失败，请点击“连接 / 刷新状态”重试",
        "ja": "書込失敗。「接続 / 状態更新」を押して再試行してください",
        "en": "Write failed. Click 'Attach / Refresh' and retry.",
    },
    "ce.write_fail_short": {"zh": "写入失败", "ja": "書込失敗", "en": "Write Failed"},
    "ce.write_fail_dlg": {
        "zh": "写入 fefw_trainer_mods.dll 失败，请确认游戏与 Mod 状态。",
        "ja": "fefw_trainer_mods.dll への書込に失敗しました。ゲームとModの状態を確認してください。",
        "en": "Failed to write to fefw_trainer_mods.dll. Check game and mod status.",
    },
    "ce.link_no_proc": {
        "zh": "未找到运行中的 fefw.exe（请先启动游戏）",
        "ja": "実行中の fefw.exe が見つかりません（先にゲームを起動してください）",
        "en": "Running fefw.exe not found (launch game first)",
    },
    "ce.link_open_fail": {
        "zh": "无法打开 fefw.exe 进程",
        "ja": "fefw.exe プロセスを開けません",
        "en": "Unable to open fefw.exe process",
    },
    "ce.link_no_mod": {
        "zh": "游戏已运行，但未加载 {dll}",
        "ja": "ゲーム起動中ですが {dll} が読み込まれていません",
        "en": "Game running, but {dll} is not loaded",
    },
    "ce.link_read_fail": {
        "zh": "读取模块内存失败",
        "ja": "モジュールメモリの読込に失敗しました",
        "en": "Failed to read module memory",
    },
    "ce.link_ok_v2": {
        "zh": "已连接 fefw.exe (PID={pid}) v2(支持原配武器) @ {addr}",
        "ja": "fefw.exe に接続 (PID={pid}) v2(初期装備対応) @ {addr}",
        "en": "Attached fefw.exe (PID={pid}) v2 (Gear supported) @ {addr}",
    },
    "ce.link_ok_v1": {
        "zh": "已连接 fefw.exe (PID={pid}) v1(重启游戏后启用原配武器) @ {addr}",
        "ja": "fefw.exe に接続 (PID={pid}) v1(再起動で初期装備有効) @ {addr}",
        "en": "Attached fefw.exe (PID={pid}) v1 (Restart for gear support) @ {addr}",
    },
    "ce.link_no_sig": {
        "zh": "未找到 ControlBlock 签名",
        "ja": "ControlBlock シグネチャが見つかりません",
        "en": "ControlBlock signature not found",
    },

    # Unit Stat & Level Editor
    "stat.title": {"zh": "角色数值与等级编辑", "ja": "ユニット能力・Lv編集", "en": "Unit Stat & Level Editor"},
    "stat.cur_unit_empty": {"zh": "当前角色: -", "ja": "現在のユニット: -", "en": "Current Unit: -"},
    "stat.cur_unit_fmt": {
        "zh": "当前角色: {name}  ({force})",
        "ja": "現在のユニット: {name}  ({force})",
        "en": "Current Unit: {name}  ({force})",
    },
    "stat.follow_main": {"zh": "跟随主列表选中角色", "ja": "メイン選択に追従", "en": "Follow Main Selection"},
    "stat.refresh": {"zh": "读取刷新", "ja": "再読込", "en": "Reload"},
    "stat.basic_box": {"zh": "等级 / 经验 / HP", "ja": "Lv / EXP / HP", "en": "Level / EXP / HP"},
    "stat.lv": {"zh": "等级 Lv:", "ja": "Lv:", "en": "Level:"},
    "stat.exp": {"zh": "经验 EXP:", "ja": "EXP:", "en": "EXP:"},
    "stat.cur_hp": {"zh": "当前 HP:", "ja": "現在 HP:", "en": "Current HP:"},
    "stat.full_hp": {"zh": "回满 HP", "ja": "HP全回復", "en": "Full HP"},
    "stat.table_box": {"zh": "9 项能力值编辑（修改“总能力值”或“成长加成”会自动联动）", "ja": "9種能力値編集（合計値と成長加算は自動連動）", "en": "9 Stats Editor (Total and Bonus stay synced)"},
    "stat.col_stat": {"zh": "能力", "ja": "能力", "en": "Stat"},
    "stat.col_base": {"zh": "基础", "ja": "基礎", "en": "Base"},
    "stat.col_bonus": {"zh": "成长加成", "ja": "成長加算", "en": "Bonus"},
    "stat.col_total": {"zh": "总能力值", "ja": "合計値", "en": "Total"},
    "stat.col_cap": {"zh": "上限", "ja": "上限", "en": "Cap"},
    "stat.hp_max_label": {"zh": "HP (最大)", "ja": "HP (最大)", "en": "Max HP"},
    "stat.btn_recalc": {"zh": "按当前等级重算期望值", "ja": "現在Lvの期待値に計算", "en": "Recalc Expected for Lv"},
    "stat.btn_max_cap": {"zh": "全部设为上限", "ja": "全て上限に設定", "en": "Set All to Cap"},
    "stat.btn_zero_bonus": {"zh": "成长加成清零", "ja": "成長加算を0に", "en": "Reset Bonuses to 0"},
    "stat.btn_apply": {"zh": "应用修改到游戏", "ja": "変更をゲームに適用", "en": "Apply Changes"},
    "stat.status_ready": {"zh": "已读取当前角色数据", "ja": "ユニットデータを読込済み", "en": "Loaded unit data"},
    "stat.status_applied": {"zh": "已写入内存！（Lv={lv}, EXP={exp}, HP={hp}/{max_hp}）", "ja": "メモリへ書込完了！（Lv={lv}, EXP={exp}, HP={hp}/{max_hp}）", "en": "Applied! (Lv={lv}, EXP={exp}, HP={hp}/{max_hp})"},
    "stat.status_read_fail": {"zh": "读取角色数据失败（请确认游戏已加载存档且角色有效）", "ja": "読込失敗（セーブ読込済みか確認してください）", "en": "Failed to read unit data (check save/unit state)"},
    "stat.err_invalid": {"zh": "请输入有效的整数数值", "ja": "有効な整数を入力してください", "en": "Please enter valid integer values."},
    "stat.err_write": {"zh": "写入内存失败，请检查进程连接状态", "ja": "メモリ書込に失敗しました。接続状態を確認してください", "en": "Failed to write to process memory."},
}
