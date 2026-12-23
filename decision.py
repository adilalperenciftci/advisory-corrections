RULE = {
    "go_flipped_min": 100,
    "go_real_min": 24,
    "stop_flipped_below": 40,
    "stop_real_below": 15,
    "required_sample": 30,
}


def decide(flipped, real, answered):
    if (
        not all(isinstance(value, int) for value in (flipped, real, answered))
        or flipped < 0
        or real < 0
        or answered < 0
        or real > answered
        or answered > RULE["required_sample"]
    ):
        raise ValueError("invalid decision counts")
    if answered < RULE["required_sample"]:
        return "UNCLEAR"
    if flipped >= RULE["go_flipped_min"] and real >= RULE["go_real_min"]:
        return "GO"
    if flipped < RULE["stop_flipped_below"] or real < RULE["stop_real_below"]:
        return "STOP"
    return "UNCLEAR"
