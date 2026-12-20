"""从带 UTC 偏移的出生时刻排四柱。历算由可选的 lunar-python 完成。"""

from datetime import datetime, timedelta, timezone
import re


TERM_TIMEZONE = timezone(timedelta(hours=8))
TIMESTAMP = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})[T ]([0-9]{2}):([0-9]{2})(?::([0-9]{2}))?(Z|[+-][0-9]{2}:[0-9]{2})"
)


def clock_fields(value):
    match = TIMESTAMP.fullmatch(value)
    if not match:
        raise ValueError("出生时刻应包含日期、时间和实际 UTC 偏移，例如 2024-08-07T08:10+08:00。")
    year, month, day, hour, minute, second, offset = match.groups()
    clock = int(hour), int(minute), int(second or "0")
    if offset == "Z":
        zone = timezone.utc
    else:
        hours, minutes = map(int, offset[1:].split(":"))
        if hours >= 24 or minutes >= 60:
            raise ValueError("无效的 UTC 偏移。请按出生时刻的当地民用时间核对。")
        sign = 1 if offset[0] == "+" else -1
        zone = timezone(sign * timedelta(hours=hours, minutes=minutes))
    return tuple(map(int, (year, month, day))), clock, zone


def term_record(term):
    solar = term.getSolar()
    time = datetime.fromisoformat(solar.toYmdHms()).replace(tzinfo=TERM_TIMEZONE)
    return {"name": term.getName(), "time": time.isoformat()}


def calculate_pillars(timestamp, lunar_input=False, leap_month=False, day_boundary="midnight"):
    date, clock, zone = clock_fields(timestamp)
    if day_boundary not in ("midnight", "zi"):
        raise ValueError("日柱换日口径须为 midnight 或 zi。")
    try:
        from lunar_python import Lunar, LunarYear, Solar
    except ModuleNotFoundError as error:
        if error.name != "lunar_python":
            raise
        raise ValueError("按生日排盘需要 lunar-python，见 scripts/requirements-calendar.txt。") from error

    if lunar_input:
        year, month, day = date
        datetime(year, month, 1, *clock, tzinfo=zone)
        signed_month = -month if leap_month else month
        month_data = LunarYear.fromYear(year).getMonth(signed_month)
        if month_data is None or not 1 <= day <= month_data.getDayCount():
            raise ValueError("给定农历日期不存在，请核对大小月或闰月。")
        solar = Lunar.fromYmdHms(year, signed_month, day, *clock).getSolar()
        date = solar.getYear(), solar.getMonth(), solar.getDay()

    if (1582, 10, 5) <= date <= (1582, 10, 14):
        raise ValueError("历库的公历历元跳过 1582 年 10 月 5 至 14 日。请提供已核对的四柱。")
    local_time = datetime(*date, *clock, tzinfo=zone)
    term_time = local_time.astimezone(TERM_TIMEZONE)

    # 年、月按历库的 UTC+08:00 节令表比较。日、时用当地钟面日期。
    term_lunar = Solar.fromYmdHms(term_time.year, term_time.month, term_time.day,
                                 term_time.hour, term_time.minute, term_time.second).getLunar()
    wall_lunar = Solar.fromYmdHms(*date, *clock).getLunar()
    year_month = term_lunar.getYearInGanZhiExact(), term_lunar.getMonthInGanZhiExact()
    day = wall_lunar.getDayInGanZhiExact2() if day_boundary == "midnight" else wall_lunar.getDayInGanZhiExact()
    hour = wall_lunar.getTimeInGanZhi()
    pillars = [*year_month, day, hour]

    month_start = term_record(term_lunar.getPrevJie())
    month_end = term_record(term_lunar.getNextJie())
    calendar = {
        "input_calendar": "中国农历" if lunar_input else "公历",
        "input_timestamp": timestamp,
        "leap_month": leap_month,
        "local_time": local_time.isoformat(),
        "time_at_utc8": term_time.isoformat(),
        "day_boundary": day_boundary,
        "month_start": month_start,
        "month_end": month_end,
        "days_since_month_start": (term_time - datetime.fromisoformat(month_start["time"])).days,
    }
    if local_time.hour == 23:
        if day_boundary == "midnight":
            alternate_boundary, alternate_day = "zi", wall_lunar.getDayInGanZhiExact()
        else:
            alternate_boundary, alternate_day = "midnight", wall_lunar.getDayInGanZhiExact2()
        calendar["alternate_day_boundary"] = {"day_boundary": alternate_boundary,
                                               "pillars": [*year_month, alternate_day, hour]}
    return pillars, calendar
