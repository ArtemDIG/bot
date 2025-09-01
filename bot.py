import asyncio
import logging
import math
import os
import io

from aiogram import Bot, Dispatcher, Router, types
from aiogram.filters import Command
from aiogram.types import BufferedInputFile

router = Router()

def simulate_motion_uniform(x0, y0, v0, angle_deg, duration, dt=1.0):
    if dt <= 0:
        raise ValueError("dt должно быть > 0")
    if duration < 0:
        raise ValueError("duration должно быть >= 0")
    angle_rad = math.radians(angle_deg)
    dirx, diry = math.cos(angle_rad), math.sin(angle_rad)
    points = []
    steps = int(math.floor(duration / dt)) + 1
    for i in range(steps + 1):
        t = min(i * dt, duration)
        s = v0 * t
        x = x0 + dirx * s
        y = y0 + diry * s
        points.append((round(t, 6), x, y))
        if t >= duration:
            break
    return points

def simulate_motion_accelerated(x0, y0, v0, v, angle_deg, duration, dt=1.0):
    if duration <= 0:
        return [(0.0, x0, y0)]
    if dt <= 0:
        raise ValueError("dt должно быть > 0")
    angle_rad = math.radians(angle_deg)
    dirx, diry = math.cos(angle_rad), math.sin(angle_rad)
    a = (v - v0) / duration
    points = []
    steps = int(math.floor(duration / dt)) + 1
    for i in range(steps + 1):
        t = min(i * dt, duration)
        s = v0 * t + 0.5 * a * t * t
        x = x0 + dirx * s
        y = y0 + diry * s
        points.append((round(t, 6), x, y))
        if t >= duration:
            break
    return points

def format_points_text(points, max_chars=3500, precision=2):
    lines = []
    for t, x, y in points:
        lines.append(f"t={t:g}s: x={x:.{precision}f}, y={y:.{precision}f}")
    text = "\n".join(lines)
    if len(text) <= max_chars:
        return text, False
    return None, True

def points_to_csv_bytes(points, precision=6):
    buf = io.StringIO()
    buf.write("t,x,y\n")
    for t, x, y in points:
        buf.write(f"{t:.6f},{x:.{precision}f},{y:.{precision}f}\n")
    data = buf.getvalue().encode("utf-8")
    buf.close()
    return data

@router.message(Command("start"))
async def cmd_start(msg: types.Message):
    await msg.answer(
        "Привет! Я считаю траектории.\n"
        "Команды:\n"
        "/line_uniform x0 y0 v0 angle duration [dt]\n"
        "/line_accel   x0 y0 v0 v angle duration [dt]\n"
        "Примеры:\n"
        "/line_uniform -3395.3105889956482 -14248.138377161624 20 -118 10 1\n"
        "/line_accel -3395.31 -14248.14 10 25 -118 12 0.5"
    )

@router.message(Command("help"))
async def cmd_help(msg: types.Message):
    await cmd_start(msg)

def parse_floats(parts, expected_min, expected_max):
    if len(parts) < expected_min or len(parts) > expected_max:
        return None, f"Ожидалось от {expected_min} до {expected_max} параметров, получено {len(parts)}"
    try:
        vals = [float(p.replace(",", ".")) for p in parts]
    except ValueError:
        return None, "Не удалось преобразовать параметры в числа."
    return vals, None

@router.message(Command("line_uniform"))
async def line_uniform(msg: types.Message):
    parts = (msg.text or "").split(maxsplit=1)
    if len(parts) == 1:
        await msg.answer("Использование: /line_uniform x0 y0 v0 angle duration [dt]")
        return
    args = parts[1].split()
    vals, err = parse_floats(args, 5, 6)
    if err:
        await msg.answer(f"Ошибка: {err}\nПример: /line_uniform -3395.31 -14248.14 20-118 10 1")
        return
    x0, y0, v0, angle, duration = vals[:5]
    dt = vals[5] if len(vals) >= 6 else 1.0
    max_points = 100000
    steps_est = int(duration / dt) + 1 if dt > 0 else max_points + 1
    if steps_est > max_points:
        await msg.answer(f"Слишком мелкий шаг dt для такой длительности: ~{steps_est} точек. Увеличьте dt или уменьшите duration.")
        return
    try:
        pts = simulate_motion_uniform(x0, y0, v0, angle, duration, dt)
    except Exception as e:
        await msg.answer(f"Ошибка вычислений: {e}")
        return
    header = (
        f"Равномерное движение\n"
        f"x0={x0}, y0={y0}, v0={v0}, angle={angle}°, duration={duration}s, dt={dt}s\n"
    )
    text, too_long = format_points_text(pts, max_chars=3500, precision=2)
    if not too_long:
        await msg.answer(header + text)
        return
    csv_bytes = points_to_csv_bytes(pts, precision=6)
    file = BufferedInputFile(csv_bytes, filename="line_uniform.csv")
    await msg.answer_document(file, caption=header.strip())

@router.message(Command("line_accel"))
async def line_accel(msg: types.Message):
    parts = (msg.text or "").split(maxsplit=1)
    if len(parts) == 1:
        await msg.answer("Использование: /line_accel x0 y0 v0 v angle duration [dt]")
        return
    args = parts[1].split()
    vals, err = parse_floats(args, 6, 7)
    if err:
        await msg.answer(f"Ошибка: {err}\nПример: /line_accel -3395.31 -14248.14 10 25 -118 12 0.5")
        return
    x0, y0, v0, v, angle, duration = vals[:6]
    dt = vals[6] if len(vals) >= 7 else 1.0
    max_points = 100000
    steps_est = int(duration / dt) + 1 if dt > 0 else max_points + 1
    if steps_est > max_points:
        await msg.answer(f"Слишком мелкий шаг dt для такой длительности: ~{steps_est} точек. Увеличьте dt или уменьшите duration.")
        return
    try:
        pts = simulate_motion_accelerated(x0, y0, v0, v, angle, duration, dt)
    except Exception as e:
        await msg.answer(f"Ошибка вычислений: {e}")
        return
    header = (
        f"Равнопеременное движение\n"
        f"x0={x0}, y0={y0}, v0={v0}, v={v}, angle={angle}°, duration={duration}s, dt={dt}s\n"
    )
    text, too_long = format_points_text(pts, max_chars=3500, precision=2)
    if not too_long:
        await msg.answer(header + text)
        return
    csv_bytes = points_to_csv_bytes(pts, precision=6)
    file = BufferedInputFile(csv_bytes, filename="line_accel.csv")
    await msg.answer_document(file, caption=header.strip())

async def main():
    logging.basicConfig(level=logging.INFO)
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError("Не найден BOT_TOKEN в окружении. Установите: export BOT_TOKEN=ВашТокен")
    bot = Bot(token)
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)
    
if __name__ == "__main__":
      asyncio.run(main())
