"""Editable SVG brush and ribbon arrows sized from their actual Bézier routes."""

from bisect import bisect_right
from math import atan2, ceil, degrees, pi, sin


def _point(value):
    return f"{value.real:.2f} {value.imag:.2f}"


def _curve_point(start, control1, control2, end, t):
    s = 1 - t
    return s**3 * start + 3 * s**2 * t * control1 + 3 * s * t**2 * control2 + t**3 * end


def _route(start, segments):
    points = [complex(*start)]
    distances = [0.0]
    for segment in segments:
        control1 = complex(*segment[:2])
        control2 = complex(*segment[2:4])
        end = complex(*segment[4:])
        origin = points[-1]
        steps = max(12, ceil((abs(control1 - origin) + abs(control2 - control1) + abs(end - control2)) / 3))
        for i in range(1, steps + 1):
            sample = _curve_point(origin, control1, control2, end, i / steps)
            distance = abs(sample - points[-1])
            if distance > 1e-6:
                points.append(sample)
                distances.append(distances[-1] + distance)
    return points, distances


def _smooth(points):
    """Use midpoint quadratics to keep the brush contour editable and smooth."""
    commands = [f"M {_point(points[0])}"]
    for here, following in zip(points[1:-1], points[2:]):
        commands.append(f"Q {_point(here)} {_point((here + following) / 2)}")
    commands.append(f"L {_point(points[-1])}")
    return " ".join(commands)


def ink_arrow(start, *segments, color="#344054", width=2.4, head=14,
              style="quill", pattern=None, roughness=0.8):
    """Draw a route from cubic control points, with pressure and dash cadence in SVG units.

    The final point sets the tip and the exit tangent sets its orientation.
    Use style='quill', 'hook', or 'ribbon'. Set head=0 for a shared branch stem.
    """
    if style not in {"quill", "hook", "ribbon"}:
        raise ValueError(f"Unknown arrow style: {style}")
    if width <= 0 or head < 0 or (style == "ribbon" and head == 0):
        raise ValueError("Use a positive width and a nonnegative head size; ribbons need a head")
    if pattern is not None and (pattern[0] <= 0 or pattern[1] <= 0):
        raise ValueError("Dash and gap must both be positive")
    points, distances = _route(start, segments)
    length = distances[-1]
    if not length:
        raise ValueError("The arrow route must have nonzero length")
    head = min(head, length * 0.48)

    def point_at(distance):
        index = min(bisect_right(distances, distance) - 1, len(points) - 2)
        fraction = (distance - distances[index]) / (distances[index + 1] - distances[index])
        return points[index] + fraction * (points[index + 1] - points[index])

    def frame(distance):
        delta = min(2.0, length / 4)
        tangent = point_at(min(distance + delta, length)) - point_at(max(distance - delta, 0))
        normal = (tangent / abs(tangent) if tangent else 1) * 1j
        t = distance / length
        sway = roughness * (0.67 * sin(t * 2 * pi) + 0.30 * sin(distance / 8.0)) * sin(pi * t)
        return point_at(distance) + normal * sway, normal

    def edges(low, high, half_width, capped):
        steps = max(3, ceil((high - low) / 3.4))
        left, right = [], []
        for i in range(steps + 1):
            t = i / steps
            d = low + (high - low) * t
            center, normal = frame(d)
            pressure = 0.84 + 0.14 * sin(d / 10 + 0.3) + 0.15 * sin(d / 21 + 0.6)
            if capped:
                pressure *= 0.4 + 0.6 * min(t * 5, (1 - t) * 5, 1)
            left.append(center + normal * half_width * pressure)
            right.append(center - normal * half_width * (pressure + 0.13 * sin(d / 15)))
        return left, right

    parts = [f'<g fill="{color}">']
    if style == "ribbon":
        # The hollow broad arrow uses the same centerline at any length.
        left, right = edges(0, length - head * 0.82, width / 2, False)
        tip = points[-1]
        base = (left[-1] + right[-1]) / 2
        span = right[-1] - left[-1]
        outline = _smooth(left)
        outline += f" L {_point(base - span * 1.04)} Q {_point(tip - span * 0.15)} {_point(tip)}"
        outline += f" Q {_point(tip + span * 0.35)} {_point(base + span * 1.10)}"
        outline += _smooth(right[::-1]).replace("M ", " L ", 1) + " Z"
        parts.append(f'<path d="{outline}" fill="#fff" stroke="{color}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>')
        for fraction in (0.08, 0.13, 0.18, 0.23, 0.28):
            distance = (length - head) * fraction
            center, normal = frame(distance)
            toward = normal * -1j
            from_pt = center - normal * width * 0.33 + toward * 1.7
            to_pt = center + normal * width * 0.34 - toward * 1.7
            parts.append(f'<path d="M {_point(from_pt)} L {_point(to_pt)}" stroke="{color}" stroke-width="1.05" stroke-linecap="round"/>')
    else:
        stop = length - (head * 0.24 if style == "quill" else head * 0.10)
        cursor = 0.0
        index = 0
        while cursor < stop:
            if pattern:
                dash, gap = pattern
                high = min(stop, cursor + dash * (0.86, 1.1, 1.23, 0.94)[index % 4])
            else:
                high = stop
            left, right = edges(cursor, high, width / 2, capped=True)
            parts.append(f'<path d="{_smooth(left + right[::-1])} Z"/>')
            if pattern is None:
                break
            cursor = high + gap * (0.90, 1.08, 1.00)[index % 3]
            index += 1
        if head:
            tip = points[-1]
            tangent = tip - points[-2]
            angle = degrees(atan2(tangent.imag, tangent.real))
            # Two unequal curved wings, drawn as ink outlines instead of marker triangles.
            profiles = {
                "quill": "M-14-6.4C-9.8-6-3.5-3.6.3-.5Q1.4.4-.2 1.3C-4.3 3.3-8.2 5.5-10.4 7.2C-11.5 8-12.8 6.6-11.8 5.5C-10 3.2-7.6 1.7-5.7.6C-8.8-.5-13.2-2.6-14.6-4.1C-15.9-5-15.3-6.4-14-6.4Z",
                "hook": "M-15-4.8C-11.4-5.7-4.9-2.3.1-.6Q1.7.1.2 1.3C-4.6 4.4-5.9 8.2-9 9.3C-10.4 9.8-11.1 8.7-10.3 7.8C-8.1 5.9-6.9 3.2-3.7.9C-7.9-.3-11.3-3.1-14.9-2.6C-16.8-2.4-16.7-4.4-15-4.8Z",
            }
            profile = profiles[style]
            parts.append(f'<path d="{profile}" transform="translate({_point(tip)}) rotate({angle:.1f}) scale({head / 15:.3f})"/>')
    parts.append("</g>")
    return "\n".join(parts)
