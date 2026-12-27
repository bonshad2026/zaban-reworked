from enum import StrEnum


class Level(StrEnum):
    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"
    C1 = "C1"
    C2 = "C2"


expectations = {
    Level.A1: (
        "Use very common words, basic phrases and concrete personal topics. Rephrase simply when needed.",
        "Look for basic words and memorized phrases, recognizable simple forms, short utterances with pauses, "
        "basic links such as 'and', and supported replies about personal details.",
    ),
    Level.A2: (
        "Use short sentences and everyday vocabulary for familiar routines, shopping or plans.",
        "Look for enough everyday vocabulary for routine tasks, control of some simple forms despite basic errors, "
        "short understandable stretches despite hesitation, basic connectors and direct exchanges.",
    ),
    Level.B1: (
        "Use familiar topics, invite descriptions of experiences, and ask for brief reasons when appropriate.",
        "Look for vocabulary and paraphrase on familiar topics, reasonable control of common patterns, sustained "
        "understandable speech despite planning pauses, connected sequences and follow-ups that check understanding.",
    ),
    Level.B2: (
        "Use natural English on concrete or abstract topics and invite a supported opinion or comparison.",
        "Look for varied language and some complex forms, good control with occasional slips, generally steady "
        "pacing, clear links between ideas, and spontaneous interaction that develops the discussion.",
    ),
    Level.C1: (
        "Use flexible, natural English on nuanced topics and invite a qualified viewpoint or interpretation.",
        "Look for broad, precise and register-appropriate language, consistently high control, mostly effortless "
        "speech, well-organized connections, and skillful contributions that build on the other speaker.",
    ),
    Level.C2: (
        "Use sophisticated but natural English and make room for subtle distinctions and shifts in register.",
        "Look for fine shades of meaning and flexible reformulation, sustained control even in complex language, "
        "smooth recovery from difficulty, deliberate organization and sensitivity to implied meaning in interaction.",
    ),
}


def conversation_guidance(level):
    return f"Pitch your English at the learner's selected CEFR level {level}: {expectations[level][0]}" if level else ""


def assessment_guidance(level):
    if not level:
        return ""
    return (
        f"Use the selected CEFR level {level} as the benchmark, not as evidence of ability. "
        f"{expectations[level][1]} "
        "Apply these expectations to range, accuracy, fluency, coherence and interaction. Count a strength when "
        "its evidence meets or exceeds this level, even if the language is simple. In accuracy, deduct for errors "
        "that impede understanding or show a lack of control expected at this level. Do not deduct for avoiding "
        "higher-level forms or reward advanced-looking language without evidence. If a task did not offer a fair "
        "chance to demonstrate a criterion at this level, return null rather than assuming weakness."
    )
