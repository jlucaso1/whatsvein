"""Shared harness helpers for parcel 11 slice 11a."""
P = "parcel11_voip"


def esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def q(text) -> str:
    return f'"{esc(str(text))}"'


def boolean(value) -> str:
    return "true" if value else "false"


def opt_num(value) -> str:
    return "-1" if value is None else str(value)


def format_proj(values) -> str:
    return "|".join(str(v) for v in values)


def spec_expr(spec) -> str:
    seq, ts, marker, payload = spec[:4]
    ssrc = spec[4] if len(spec) > 4 else 0x2DA04DD6
    return (f"video_packet({seq}, {ts}, {boolean(marker)}, "
            f"{payload}, {ssrc})")


