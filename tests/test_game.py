"""会话测试（docs/05 §2.4 UT-G-01～UT-G-16）。

人造 18×20 关卡，不需要显示设备；step 的 dt 固定为 PHYSICS_DT。
"""

import pytest

from src.config import CANVAS_H, PHYSICS_DT, RESPAWN_INVINCIBLE_MS, SCORE_FIREKILL, TILE
from src.entities.base import InputIntent, PowerState
from src.entities.enemies import Shellbug
from src.entities.items import Mushroom
from src.entities.props import Goal
from src.game import LevelSession, SessionState, flag_score
from src.storage import Profile

ROWS, COLS = 18, 20
GROUND_ROW = 17
DT = PHYSICS_DT


def make_tiles(ground: bool = True, coins: tuple[tuple[int, int], ...] = ()) -> list[str]:
    rows = ["." * COLS for _ in range(ROWS)]
    if ground:
        rows[GROUND_ROW] = "#" * COLS
    for col, row in coins:
        line = list(rows[row])
        line[col] = "c"
        rows[row] = "".join(line)
    return rows


def make_session(tiles=None, spawn=(2, 16), entities=None, items=None,
                 profile=None, lives=3, power=None) -> LevelSession:
    tiles = tiles if tiles is not None else make_tiles()
    data = {
        "id": "test", "name": "测试", "theme": "grass",
        "cols": len(tiles[0]), "rows": len(tiles),
        "time": 300, "spawn": list(spawn), "tiles": tiles,
        "entities": entities or [], "items": items or {},
    }
    return LevelSession.from_dict(data, profile or Profile(), lives, 0, power)


def step(session: LevelSession, intent: InputIntent, n: int = 1) -> None:
    for _ in range(n):
        session.step(intent, DT)


def shroom(col: int, row: int = 16) -> dict:
    return {"type": "patrol_shroom", "col": col, "row": row}


def place_above(player, target) -> None:
    """把玩家放到目标敌人头顶（脚底进入可踩带），并给一个下落速度。"""
    player.body.x = target.body.x
    player.body.y = target.body.y + 6 - player.body.h
    player.body.vy = 200.0
    player.on_ground = False


def drop_above(player, target, height: float = 80.0) -> None:
    """把玩家放到目标正上方并给一个下落速度，模拟从空中落到平台上。"""
    player.body.x = target.body.x + 30
    player.body.y = target.body.y - height
    player.body.vy = 120.0
    player.on_ground = False


def event_kinds(session: LevelSession) -> list[str]:
    return [e.kind for e in session.take_events()]


# —— UT-G-01～03 加载与静止 ——

def test_load_entities_and_stand_on_ground():
    session = make_session(entities=[
        shroom(6),
        {"type": "checkpoint", "col": 8, "row": 16},
        {"type": "goal", "col": 12, "row": 16},
    ])
    assert len(session.enemies) == 1
    assert len(session.props) == 2
    assert session.goal is not None
    assert session.player.body.bottom == pytest.approx(GROUND_ROW * TILE)


def test_idle_one_second_no_sink_no_drift():
    session = make_session()
    x0, y0 = session.player.body.x, session.player.body.y
    step(session, InputIntent(), 120)
    assert session.player.body.x == pytest.approx(x0)
    assert session.player.body.y == pytest.approx(y0)


def test_long_run_no_accumulated_error():
    session = make_session()
    bottom0 = session.player.body.bottom
    step(session, InputIntent(), 600)
    assert abs(session.player.body.bottom - bottom0) <= 2
    assert session.player.body.x == pytest.approx(87.0)      # 2*40 + (40-26)/2


# —— UT-G-04～08 踩踏、连击、火球 ——

def test_stomp_shroom_scores_and_removes_it():
    session = make_session(entities=[shroom(6)])
    place_above(session.player, session.enemies[0])
    session.step(InputIntent(), DT)
    assert session.score == 100
    assert session.player.stomp_chain == 1
    assert session.player.body.vy < 0
    assert "stomp" in event_kinds(session)
    step(session, InputIntent(), 50)                        # 等待 squash（350ms）结束
    assert session.enemies == []


def test_stomp_chain_scores_100_then_200():
    session = make_session(entities=[shroom(6), shroom(9)])
    place_above(session.player, session.enemies[0])
    session.step(InputIntent(), DT)
    place_above(session.player, session.enemies[1])
    session.step(InputIntent(), DT)
    assert session.score == 300
    assert session.player.stomp_chain == 2


def test_stomp_chain_resets_after_landing():
    session = make_session(entities=[shroom(6), shroom(9), shroom(13)])
    place_above(session.player, session.enemies[0])
    session.step(InputIntent(), DT)
    place_above(session.player, session.enemies[1])
    session.step(InputIntent(), DT)
    for _ in range(240):                                    # 落回地面
        session.step(InputIntent(), DT)
        if session.player.on_ground:
            break
    assert session.player.on_ground
    assert session.player.stomp_chain == 0
    place_above(session.player, session.enemies[0])
    session.step(InputIntent(), DT)
    assert session.score == 400                             # 300 + 重新从 100 起


def test_fireball_kills_shroom():
    session = make_session(entities=[shroom(8)])
    session.player.power = PowerState.FIRE
    session.player.spawn_requests.append(
        ("fireball", session.enemies[0].body.x + 10, session.enemies[0].body.y + 18, 1))
    session.step(InputIntent(), DT)                         # 生成火球
    step(session, InputIntent(), 2)
    assert session.enemies == []
    assert session.knocked                              # 击飞后进入翻倒掉落表现
    assert session.score >= SCORE_FIREKILL


def test_fireball_cooldown_and_onscreen_cap():
    session = make_session()
    session.player.power = PowerState.FIRE
    session.step(InputIntent(fire_pressed=True), DT)
    assert len(session.fireballs) == 1
    session.step(InputIntent(fire_pressed=True), DT)        # 冷却期内
    assert len(session.fireballs) == 1
    session.player.fire_cd_ms = 0.0
    session.step(InputIntent(fire_pressed=True), DT)
    assert len(session.fireballs) == 2
    session.player.fire_cd_ms = 0.0
    session.step(InputIntent(fire_pressed=True), DT)        # 屏上已达上限
    assert len(session.fireballs) == 2


def test_fireball_moves_after_firing():
    """火球被创建后必须随步进移动，不能驻留在原地。"""
    session = make_session()
    session.player.power = PowerState.FIRE
    session.step(InputIntent(fire_pressed=True), DT)
    ball = session.fireballs[0]
    start_x = ball.body.x
    for _ in range(10):
        session.step(InputIntent(), DT)
    assert ball.alive
    assert ball.body.x > start_x


def test_fireball_keeps_bouncing():
    """按 SMB1：落地持续弹跳，不再「两次落地就消失」（地面/水管手感一致）。"""
    session = make_session()
    session.player.power = PowerState.FIRE
    session.step(InputIntent(fire_pressed=True), DT)
    ball = session.fireballs[0]
    for _ in range(120):            # 1.0s，旧规则会在 ~0.67s 内因两次弹跳消失
        session.step(InputIntent(), DT)
    assert ball.alive


def test_fire_input_buffer():
    """冷却期间按下 X 会被记住，冷却结束后自动补发一颗。"""
    session = make_session()
    session.player.power = PowerState.FIRE
    session.step(InputIntent(fire_pressed=True), DT)
    assert len(session.fireballs) == 1
    session.step(InputIntent(fire_pressed=True), DT)        # 冷却中按下 → 缓冲
    assert len(session.fireballs) == 1
    session.player.fire_cd_ms = 0.0
    session.step(InputIntent(), DT)                          # 没有新按键，靠缓冲补发
    assert len(session.fireballs) == 2


def test_fire_at_screen_cap_does_not_emit_sound():
    """屏上已满 2 颗时按 X 应完全无效：不再播 fire 音效。"""
    session = make_session()
    session.player.power = PowerState.FIRE
    session.step(InputIntent(fire_pressed=True), DT)
    session.player.fire_cd_ms = 0.0
    session.step(InputIntent(fire_pressed=True), DT)
    assert len(session.fireballs) == 2
    session.take_events()
    session.player.fire_cd_ms = 0.0
    session.step(InputIntent(fire_pressed=True), DT)
    assert "fire" not in event_kinds(session)


def test_sliding_shell_knocks_enemy_with_score():
    """滑行壳撞敌人：翻倒掉落 + 加分 + 音效事件。"""
    session = make_session(entities=[shroom(8)])
    shell = Shellbug(4, 16)
    shell.state = "shell_slide"
    shell.dir = 1
    shell.body.x = session.enemies[0].body.x - 40
    session.enemies.append(shell)
    score_before = session.score
    step(session, InputIntent(), 20)
    assert session.enemies[0] is shell              # 只剩壳
    assert session.score > score_before
    assert session.knocked
    assert "stomp" in event_kinds(session)


def test_pit_death_is_visible_on_screen():
    """掉坑在脚底越过画面底边时触发：此时角色仍在画面内，死亡动画可见。"""
    rows = ["." * 20 for _ in range(18)]
    rows[17] = "#" * 6 + "." * 3 + "#" * 11        # 第 6~8 列是坑
    data = {"id": "t", "name": "测试", "theme": "grass", "cols": 20, "rows": 18,
            "time": 300, "spawn": [4, 16], "tiles": rows, "entities": [], "items": {}}
    session = LevelSession.from_dict(data, Profile(), 3)
    for _ in range(400):
        session.step(InputIntent(right=True), PHYSICS_DT)
        if session.state is SessionState.DYING:
            break
    assert session.state is SessionState.DYING
    assert session.player.body.bottom <= CANVAS_H + 8   # 触发时还没完全离开画面
    assert session.player.death_hold_ms > 0             # 保留可见的暂留 + 上弹


def test_death_event_emitted_while_dying():
    """死亡事件必须在 DYING 期间被消费，否则死亡音效永远不播。"""
    session = make_session()
    session.player.power = PowerState.SMALL
    assert session.player.hurt("enemy") == "die"
    session.state = SessionState.DYING
    session.step(InputIntent(), DT)
    assert "death" in event_kinds(session)


# —— UT-G-09～11 顶砖 ——

def _bump_session(power: PowerState = PowerState.SMALL, items=None) -> LevelSession:
    tiles = make_tiles()
    line = list(tiles[14])
    line[4] = "B"
    tiles[14] = "".join(line)
    session = make_session(tiles, spawn=(4, 16), items=items)
    if power is not PowerState.SMALL:
        session.player.power = power
        session.player.apply_size()
        session.player.body.y = GROUND_ROW * TILE - session.player.body.h
    return session


def test_small_bump_keeps_brick():
    session = _bump_session()
    for _ in range(480):
        session.step(InputIntent(jump_held=True, jump_pressed=True), DT)
        if "bump" in event_kinds(session):
            break
    assert session.tilemap.tile_at(4, 14) == "B"
    assert session.score == 0


def test_big_bump_breaks_brick():
    session = _bump_session(PowerState.BIG)
    broke = False
    for _ in range(480):
        session.step(InputIntent(jump_held=True, jump_pressed=True), DT)
        if "brick_break" in event_kinds(session):
            broke = True
            break
    assert broke
    assert session.tilemap.tile_at(4, 14) == "."
    assert session.score >= 50


def test_question_block_releases_mushroom():
    tiles = make_tiles()
    line = list(tiles[14])
    line[4] = "?"
    tiles[14] = "".join(line)
    session = make_session(tiles, spawn=(4, 16), items={"4,14": "mushroom"})
    for _ in range(480):
        session.step(InputIntent(jump_held=True, jump_pressed=True), DT)
        if "bump" in event_kinds(session):
            break
    assert session.tilemap.tile_at(4, 14) == "X"
    assert session.score == 50
    assert any(i.kind == "mushroom" for i in session.items)


def test_mushroom_moves_right_after_emerging():
    """顶出后应升到砖顶再向右走，而不是卡在实心砖里被弹向左。"""
    tiles = make_tiles()
    line = list(tiles[14])
    line[4:11] = "X" * 7               # 一段实心砖平台，蘑菇从最左格升起
    tiles[14] = "".join(line)
    session = make_session(tiles, spawn=(2, 16))
    session.items.append(Mushroom(4, 14))
    mushroom = session.items[-1]
    for _ in range(120):               # 0.4 s 升起 + 0.6 s 行走
        session.step(InputIntent(), DT)
    assert mushroom.dir == 1
    assert mushroom.body.x > 4 * TILE + 4


def test_stomp_idle_shell_launches_it():
    """踩静止壳应把它踢出去（按玩家朝向），而不是原地反复弹跳。"""
    session = make_session(make_tiles(), spawn=(2, 16))
    shell = Shellbug(3, 16)
    shell.state = "shell_idle"
    shell.body.h = 24
    shell.body.y += 10
    session.enemies.append(shell)
    player = session.player
    player.body.x = shell.body.x
    player.body.y = shell.body.y - player.body.h + 2   # 轻微压入壳顶，确保 AABB 重叠
    player.body.vy = 120.0
    session.step(InputIntent(), DT)
    assert shell.state == "shell_slide"
    assert shell.dir == player.facing


# —— UT-G-12～13 金币 ——

def test_coin_collect():
    session = make_session(make_tiles(coins=((2, 16),)))
    session.step(InputIntent(), DT)
    assert session.coins == 1
    assert session.score == 100
    assert session.tilemap.tile_at(2, 16) == "."


def test_hundredth_coin_gives_extra_life():
    profile = Profile(coins_total=99)
    session = make_session(make_tiles(coins=((2, 16),)), profile=profile)
    session.step(InputIntent(), DT)
    assert session.lives == 4
    assert "oneup" in event_kinds(session)


# —— UT-G-14～16 死亡、检查点、通关 ——

def test_fall_out_then_respawn():
    session = make_session(make_tiles(ground=False), spawn=(2, 0))
    for _ in range(600):
        session.step(InputIntent(), DT)
        if session.state is SessionState.DYING:
            break
    assert session.state is SessionState.DYING
    for _ in range(300):
        session.step(InputIntent(), DT)
        if session.state is SessionState.RUNNING:
            break
    assert session.state is SessionState.RUNNING
    assert session.lives == 2
    assert session.player.body.bottom == pytest.approx(TILE)
    assert session.player.invincible_ms == pytest.approx(RESPAWN_INVINCIBLE_MS)


def test_checkpoint_respawn_restores_tiles():
    tiles = make_tiles(coins=((4, 16),))
    session = make_session(tiles, entities=[{"type": "checkpoint", "col": 6, "row": 16}])
    checkpoint = session.props[0]
    session.player.body.x = checkpoint.body.x
    session.step(InputIntent(), DT)
    assert session.checkpoint == (6, 16)

    session.player.body.x = 4 * TILE                        # 去吃金币
    session.step(InputIntent(), DT)
    assert session.coins == 1

    session.player.kill()
    session.step(InputIntent(), DT)
    assert session.state is SessionState.DYING
    for _ in range(300):
        session.step(InputIntent(), DT)
        if session.state is SessionState.RUNNING:
            break
    assert session.state is SessionState.RUNNING
    assert session.player.body.x == pytest.approx(6 * TILE + 7)
    assert session.tilemap.tile_at(4, 16) == "c"            # 地形与金币复位


def test_goal_triggers_clear_bonus():
    session = make_session(entities=[{"type": "goal", "col": 10, "row": 16}])
    assert session.goal is not None
    session.player.body.x = session.goal.body.x
    session.step(InputIntent(), DT)
    assert session.state is SessionState.CLEARED
    bonus = session.clear_bonus or 0
    assert bonus == 1000 + 10 * 300 + 100     # 贴着地面抓杆 = 最低档 100
    assert session.score >= bonus


def test_flag_score_rewards_higher_grab():
    """抓杆位置越高，结算分越高（100/200/400/800/5000 分档）。"""
    goal = Goal(10, 16)
    bottom = goal.body.bottom

    goal.grab_y = bottom
    assert flag_score(goal) == 100
    goal.grab_y = bottom - goal.body.h * 0.4
    assert flag_score(goal) == 400
    goal.grab_y = bottom - goal.body.h * 0.6
    assert flag_score(goal) == 800
    goal.grab_y = goal.body.y
    assert flag_score(goal) == 5000


def test_power_state_carries_into_new_session_and_resets_on_death():
    """过关进入下一关保留变身状态，死亡重生则回到小体型。"""
    session = make_session(power=PowerState.FIRE)
    assert session.player.power is PowerState.FIRE
    assert session.player.is_big

    session.player.kill()
    session.step(InputIntent(), DT)
    assert session.state is SessionState.DYING
    for _ in range(300):
        session.step(InputIntent(), DT)
        if session.state is SessionState.RUNNING:
            break
    assert session.state is SessionState.RUNNING
    assert session.player.power is PowerState.SMALL


def test_moving_platform_is_standable_and_carries_player():
    """移动平台是单向平台：可落地、可起跳，并随平台横移。"""
    session = make_session(entities=[
        {"type": "moving_platform", "col": 6, "row": 14,
         "path": [[6, 14], [8, 14]], "speed": 60},
    ])
    platform = session.props[0]
    player = session.player
    drop_above(player, platform)

    step(session, InputIntent(), 40)
    assert player.on_ground
    assert player.body.bottom == pytest.approx(platform.body.y)

    x_before = player.body.x
    step(session, InputIntent(), 30)
    assert player.body.bottom == pytest.approx(platform.body.y)
    assert player.body.x > x_before                       # 被平台带着走

    step(session, InputIntent(jump_pressed=True, jump_held=True), 1)
    assert player.body.vy < 0                             # 站得稳才能起跳
    step(session, InputIntent(jump_held=True), 10)
    assert player.body.bottom < platform.body.y           # 可跳离平台
