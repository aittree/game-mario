"""生成 4 个关卡 JSON。

关卡布局按 docs/08 §4 的设计定位编写，输出到 assets/levels/。
可重复执行；每次生成结果一致（全部使用固定坐标与固定随机种子）。
"""

from __future__ import annotations

import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "assets" / "levels"
SOLID_FOR_ENTITY = {"#", "B", "M", "P", "?", "X"}


class Builder:
    def __init__(self, cols: int, theme: str, time: int, seed: int):
        self.cols = cols
        self.rows = 18
        self.theme = theme
        self.time = time
        self.rng = random.Random(seed)
        self.grid = [["." for _ in range(cols)] for _ in range(self.rows)]
        for y in (16, 17):
            for x in range(cols):
                self.grid[y][x] = "#"
        self.entities: list[dict] = []
        self.items: dict[str, str] = {}

    def put(self, col: int, row: int, code: str) -> None:
        if 0 <= col < self.cols and 0 <= row < self.rows:
            self.grid[row][col] = code

    def get(self, col: int, row: int) -> str:
        if 0 <= col < self.cols and 0 <= row < self.rows:
            return self.grid[row][col]
        return "#"

    def pit(self, col: int, width: int) -> None:
        for x in range(col, col + width):
            self.put(x, 16, ".")
            self.put(x, 17, ".")

    def pipe(self, col: int, height: int) -> None:
        for x in (col, col + 1):
            for y in range(16 - height, 16):
                self.put(x, y, "P")

    def row_blocks(self, col: int, row: int, codes: str) -> None:
        for i, code in enumerate(codes):
            self.put(col + i, row, code)

    def question(self, col: int, row: int, item: str) -> None:
        self.put(col, row, "?")
        self.items[f"{col},{row}"] = item

    def coin_arc(self, col: int, row: int, width: int) -> None:
        for i in range(width):
            y = row if i in (0, width - 1) else row - 1
            if self.get(col + i, y) == ".":
                self.put(col + i, y, "c")

    def coins(self, col: int, row: int, width: int) -> None:
        for i in range(width):
            if self.get(col + i, row) == ".":
                self.put(col + i, row, "c")

    def platform(self, col: int, row: int, width: int) -> None:
        for x in range(col, col + width):
            self.put(x, row, "=")

    def spikes(self, col: int, width: int) -> None:
        for x in range(col, col + width):
            if self.get(x, 15) == "." and self.get(x, 16) == "#":
                self.put(x, 15, "^")

    def enemy(self, kind: str, col: int, row: int = 15, **extra) -> None:
        if row == 15:
            for x in range(max(0, col - 1), min(self.cols, col + 2)):
                if self.grid[15][x] == "^":
                    self.grid[15][x] = "."
        item = {"type": kind, "col": col, "row": row}
        item.update(extra)
        self.entities.append(item)

    def checkpoint(self, col: int) -> None:
        self.enemy("checkpoint", col, 15)

    def goal(self, col: int) -> None:
        self.enemy("goal", col, 15)

    def build(self, level_id: str, name: str) -> dict:
        return {
            "id": level_id,
            "name": name,
            "theme": self.theme,
            "cols": self.cols,
            "rows": self.rows,
            "time": self.time,
            "spawn": [3, 15],
            "tiles": ["".join(row) for row in self.grid],
            "items": self.items,
            "entities": self.entities,
        }


def level_1() -> dict:
    """1-1 青草平原：按 SMB 1-1 的教学节奏设计（安全起跑 → 顶块 → 首只小怪 →
    六连块 → 递增水管 → 第一坑 → 龟壳 → 组合 → 终局金字塔）。"""
    b = Builder(200, "grass", 300, 101)
    for c, w in ((52, 4), (69, 5), (100, 5), (124, 5), (165, 1)):
        b.pit(c, w)
    for c, h in ((33, 2), (40, 3), (47, 3)):
        b.pipe(c, h)

    # B～E：首个问号块、六连块（左 ? 是蘑菇）、金币廊
    b.question(10, 12, "coin")
    b.row_blocks(18, 12, "?B?B?")
    b.question(18, 12, "mushroom")
    b.question(20, 12, "coin")
    b.question(22, 12, "coin")
    b.coins(26, 12, 4)

    # H：砖块走廊；K：火力奖励
    b.row_blocks(59, 12, "BBB")
    b.row_blocks(88, 12, "B?B")
    b.question(89, 12, "flower")

    # I / M / P：坑上方的金币弧
    b.coins(70, 12, 3)
    b.coins(101, 12, 3)
    b.coins(125, 12, 3)

    # J：阶梯 1/2/3 上行 + 3/2/1 下行
    for c, top in ((78, 15), (79, 14), (80, 13), (82, 13), (83, 14), (84, 15)):
        for r in range(top, 16):
            b.put(c, r, "B")

    # Q：金字塔 1..4 上行，顶上一枚金币
    for c, top in ((134, 15), (135, 14), (136, 13), (137, 12)):
        for r in range(top, 16):
            b.put(c, r, "B")
    b.coins(137, 11, 1)

    # S：悬空砖块平台 + 上方金币
    b.row_blocks(152, 13, "BBBBB")
    b.coins(153, 11, 3)

    # T：终点阶梯：4 级上行 → 1 格缺口 → 4 级下行
    for c, top in ((161, 15), (162, 14), (163, 13), (164, 12),
                   (166, 12), (167, 13), (168, 14), (169, 15)):
        for r in range(top, 16):
            b.put(c, r, "B")

    # U：终点前金币弧
    b.coins(178, 13, 5)

    # V：终点助跑阶梯，从顶端起跳够得到旗杆最高点（抓得越高结算分越多）
    for c, top in ((189, 15), (190, 14), (191, 13), (192, 12)):
        for r in range(top, 16):
            b.put(c, r, "B")

    b.enemy("patrol_shroom", 15)
    b.enemy("patrol_shroom", 38)
    b.enemy("patrol_shroom", 45)
    b.enemy("shellbug", 64)
    b.checkpoint(96)
    b.enemy("moving_platform", 99, 13, path=[[99, 13], [105, 13]], speed=60)
    b.enemy("flitter", 111, 9, amp=60, period=2.4)
    b.enemy("patrol_shroom", 116)
    b.enemy("shellbug", 119)
    b.enemy("flitter", 143, 8, amp=70, period=2.0)
    b.enemy("patrol_shroom", 174)
    b.goal(194)
    return b.build("1-1", "青草平原")


def level_2() -> dict:
    """1-2 回声洞窟：参考 SMB 1-2 —— 砖砌天花板、管道食人花、升降梯、密集金币房。"""
    b = Builder(180, "cave", 300, 202)
    for c, w in ((64, 5), (132, 5), (142, 5)):
        b.pit(c, w)
    for c, h in ((38, 2), (46, 3), (54, 2), (124, 3)):
        b.pipe(c, h)

    # A 起跑：少量金币，第一只小怪
    b.coins(7, 13, 3)

    # B 砖砌天花板走廊：贴着洞顶跳，金币铺一整排
    b.row_blocks(16, 11, "B" * 13)
    b.coins(18, 13, 9)
    b.question(31, 12, "mushroom")

    # C 管道 + 食人花（1-2 的招牌配置）
    b.enemy("pipe_bloom", 38, 13)
    b.enemy("pipe_bloom", 46, 12)

    # D 跨坑平台 + 升降梯（乘梯拿高处金币）
    b.enemy("moving_platform", 63, 13, path=[[63, 13], [69, 13]], speed=55)
    b.enemy("moving_platform", 72, 13, path=[[72, 13], [72, 9]], speed=60)
    for row in (12, 11, 10):
        b.coins(72, row, 1)

    # E 金币房：砖顶下一整排金币，尽头是火力花
    b.checkpoint(82)
    b.row_blocks(84, 11, "B" * 13)
    b.coins(84, 13, 13)
    b.question(99, 12, "flower")

    # F 双层路线：上层单向平台吃币，下层敌人巡逻
    b.platform(108, 13, 8)
    b.coins(109, 11, 6)
    b.enemy("patrol_shroom", 112)
    b.enemy("shellbug", 118)

    # G 连续双坑 + 两块移动平台
    b.enemy("moving_platform", 131, 13, path=[[131, 13], [137, 13]], speed=65)
    b.enemy("moving_platform", 141, 13, path=[[141, 13], [147, 13]], speed=75)

    # H 终点前两段阶梯，最后一段顶端起跳能碰到旗杆最高点
    for c, top in ((158, 15), (159, 14), (160, 13), (161, 12)):
        for r in range(top, 16):
            b.put(c, r, "B")
    b.coins(161, 11, 1)
    for c, top in ((169, 15), (170, 14), (171, 13), (172, 12)):
        for r in range(top, 16):
            b.put(c, r, "B")

    b.enemy("patrol_shroom", 10)
    b.enemy("patrol_shroom", 20)
    b.enemy("patrol_shroom", 30)
    b.enemy("shellbug", 42)
    b.enemy("patrol_shroom", 58)
    b.enemy("shellbug", 88)
    b.enemy("patrol_shroom", 98)
    b.enemy("flitter", 100, 9, amp=60, period=2.2)
    b.enemy("flitter", 126, 8, amp=65, period=2.0)
    b.enemy("shellbug", 138)
    b.enemy("patrol_shroom", 150)
    b.goal(174)
    return b.build("1-2", "回声洞窟")


def level_3() -> dict:
    """1-3 浮云回廊：参考 SMB 1-3 的「断桥 + 跃出水面」结构 ——
    断桥天桥与坑交替、成群飞行敌人、移动平台接力，最后回到地面爬梯抓旗。"""
    b = Builder(180, "sky", 320, 303)

    # 坑：断桥缺口正下方都是深坑
    for c, w in ((25, 3), (34, 3), (43, 4), (93, 5), (102, 5), (111, 5)):
        b.pit(c, w)

    # A 起跑：平地试跳，第一只飞行敌人
    b.coins(6, 13, 3)
    b.question(16, 12, "mushroom")

    # B 断桥：三段 row 13 单向桥，缺口正对深坑
    for c, w in ((18, 7), (28, 6), (37, 6)):
        b.platform(c, 13, w)
    for c, w in ((25, 3), (34, 3), (43, 4)):
        b.coin_arc(c, 12, w)

    # C 登高：13 → 11 → 9 三级云台
    b.platform(47, 13, 3)
    b.platform(52, 11, 3)
    b.platform(57, 9, 4)

    # D 高空天桥：断口更密，脚下是云海
    for c, w in ((62, 7), (72, 8), (83, 6)):
        b.platform(c, 9, w)
    for c, w in ((63, 5), (73, 5), (84, 4)):
        b.coins(c, 7, w)
    b.question(90, 12, "flower")          # 落地后的奖励

    # E 移动平台接力：坑宽 5，速度递增
    b.enemy("moving_platform", 92, 13, path=[[92, 13], [98, 13]], speed=60)
    b.enemy("moving_platform", 101, 13, path=[[101, 13], [107, 13]], speed=70)
    b.enemy("moving_platform", 110, 13, path=[[110, 13], [116, 13]], speed=80)
    for c in (93, 102, 111):
        b.coin_arc(c, 12, 5)

    # F 中继点与后半段金币
    b.checkpoint(120)
    b.coins(132, 13, 4)

    # G 终点：金字塔 + 助跑阶梯（顶端起跳够得到旗杆最高点）
    for c, top in ((158, 15), (159, 14), (160, 13), (161, 12)):
        for r in range(top, 16):
            b.put(c, r, "B")
    b.coins(161, 11, 1)
    for c, top in ((169, 15), (170, 14), (171, 13), (172, 12)):
        for r in range(top, 16):
            b.put(c, r, "B")

    b.enemy("patrol_shroom", 12)
    b.enemy("patrol_shroom", 20)
    b.enemy("shellbug", 30)
    b.enemy("shellbug", 40)
    b.enemy("patrol_shroom", 50)
    b.enemy("shellbug", 88)
    b.enemy("patrol_shroom", 99)
    b.enemy("shellbug", 108)
    b.enemy("patrol_shroom", 124)
    b.enemy("shellbug", 138)
    b.enemy("shellbug", 146)
    b.enemy("patrol_shroom", 156)

    for c, row, amp, period in (
            (14, 9, 55, 2.4), (27, 10, 60, 2.2), (38, 9, 60, 2.4),
            (65, 7, 65, 2.0), (75, 7, 65, 2.2),
            (100, 9, 70, 2.0), (113, 10, 65, 2.4), (150, 9, 60, 2.2)):
        b.enemy("flitter", c, row, amp=amp, period=period)

    b.goal(174)
    return b.build("1-3", "浮云回廊")


def level_4() -> dict:
    """1-4 熔火城塞：世界一的收尾 —— 尖刺走廊、管道食人花、坑上平台，
    最后用金字塔与助跑阶梯收束（抓旗杆顶端仍是最高分档）。"""
    b = Builder(190, "castle", 340, 404)

    for c, w in ((70, 5), (84, 4)):
        b.pit(c, w)
    for c, h in ((20, 2), (30, 3), (48, 3), (56, 2), (64, 3)):
        b.pipe(c, h)

    # A 入口：先给一口安全空间，再用 2 格尖刺教学
    b.coins(6, 13, 3)
    b.question(8, 12, "mushroom")
    b.spikes(16, 2)

    # B 尖刺走廊：尖刺与砖块交替，逼玩家起跳
    b.spikes(26, 3)
    b.spikes(34, 2)
    b.row_blocks(36, 12, "B?B")          # 尖刺后的落脚砖
    b.question(37, 12, "coin")
    b.spikes(44, 2)

    # C 管道食人花段
    b.enemy("pipe_bloom", 30, 12)
    b.enemy("pipe_bloom", 48, 12)
    b.enemy("pipe_bloom", 64, 12)

    # D 深坑 + 移动平台
    b.enemy("moving_platform", 69, 13, path=[[69, 13], [75, 13]], speed=60)
    b.coin_arc(70, 12, 5)
    b.enemy("moving_platform", 83, 13, path=[[83, 13], [88, 13]], speed=70)
    b.coin_arc(84, 12, 4)

    # E 中继点，之后进入高空窄路
    b.checkpoint(92)
    b.spikes(98, 3)

    # F 高空窄路：平台下方就是尖刺，失足会掉血
    b.platform(106, 13, 4)
    b.coins(107, 11, 2)
    b.spikes(106, 2)
    b.platform(114, 11, 4)
    b.coins(115, 9, 2)
    b.spikes(118, 2)

    # G 终局冲刺
    b.spikes(140, 2)
    b.question(134, 12, "flower")
    b.spikes(150, 2)
    b.coins(174, 13, 4)

    # H 金字塔 + 助跑阶梯
    for c, top in ((156, 15), (157, 14), (158, 13), (159, 12)):
        for r in range(top, 16):
            b.put(c, r, "B")
    b.coins(159, 11, 1)
    for c, top in ((178, 15), (179, 14), (180, 13), (181, 12)):
        for r in range(top, 16):
            b.put(c, r, "B")

    b.enemy("patrol_shroom", 12)
    b.enemy("shellbug", 24)
    b.enemy("flitter", 32, 9, amp=60, period=2.2)
    b.enemy("patrol_shroom", 38)
    b.enemy("shellbug", 42)
    b.enemy("patrol_shroom", 52)
    b.enemy("shellbug", 62)
    b.enemy("flitter", 66, 8, amp=65, period=2.0)
    b.enemy("patrol_shroom", 78)
    b.enemy("patrol_shroom", 90)
    b.enemy("flitter", 100, 9, amp=70, period=2.2)
    b.enemy("patrol_shroom", 104)
    b.enemy("shellbug", 110)
    b.enemy("flitter", 130, 8, amp=70, period=2.0)
    b.enemy("patrol_shroom", 136)
    b.enemy("shellbug", 144)
    b.enemy("patrol_shroom", 148)
    b.enemy("flitter", 152, 9, amp=60, period=2.2)
    b.enemy("shellbug", 164)
    b.goal(184)
    return b.build("1-4", "熔火城塞")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for level in (level_1(), level_2(), level_3(), level_4()):
        path = OUT / f"w{level['id']}.json"
        path.write_text(json.dumps(level, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {path.name}: {level['cols']}x{level['rows']}, "
              f"{len(level['entities'])} entities, {len(level['items'])} items")


if __name__ == "__main__":
    main()
