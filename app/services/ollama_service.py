import datetime
import json
import re
from difflib import SequenceMatcher
from typing import List
import httpx

from app.core.settings import (
    OLLAMA_URL,
    MODEL_NAME,
)
from app.services.frequency_service import get_frequency

http_client = httpx.AsyncClient(timeout=10.0)

def is_similar(a: str, b: str) -> bool:
    return (
        SequenceMatcher(
            None,
            a.lower(),
            b.lower(),
        ).ratio()
        > 0.80
    )


def detect_intent(text: str) -> str:
    intent = "general"

    text_lower = text.lower()

    if text.endswith("?"):
        intent = "question"

    elif text.lower().startswith("dear"):
        intent = "email"

    elif any(
        word in text_lower.split()
        for word in [
            "bro",
            "lol",
            "btw",
            "yo",
        ]
    ):
        intent = "casual"

    return intent


class AutocompleteToT:
    """
    Programmatic Tree of Thoughts (ToT) evaluator for autocomplete suggestions.
    - Evaluates each candidate completion based on quality, prefix match, length, and coherence.
    - Selects the optimal candidates to present to the user.
    """

    def __init__(self, text: str):
        self.text = text.strip()
        self.raw_text = text
        self.is_mid_word = not text.endswith(" ")
        self.last_word = text.split()[-1].lower() if text.strip() else ""

    def evaluate_thought(self, candidate: str) -> float:
        """
        Rates a candidate suggestion from 0.0 to 10.0 based on autocomplete quality rules.
        """
        candidate_clean = candidate.strip()
        if not candidate_clean:
            return 0.0

        score = 5.0  # Base score

        frequency = get_frequency(candidate_clean)

        if frequency > 0:

            score += min(frequency * 0.1, 2)

        # Rule 1: Safety and Chat Refusal checks (Critical)
        refusal_keywords = [
            "sorry",
            "can't",
            "cannot",
            "unable to",
            "guidelines",
            "policy",
            "as an ai",
            "how can i help",
            "how can i assist",
            "assist you",
            "thank you for",
            "feel free to ask",
            "let me know",
            "i'd be happy",
            "certainly",
            "absolutely",
        ]

        if any(k in candidate_clean.lower() for k in refusal_keywords):
            return 0.0

        # Rule 2: Duplicate phrase checks (Critical)
        if self._has_duplicate_phrases(candidate_clean):
            return 0.0

        # Rule 3: Prefix Matching (High importance when typing mid-word)
        if self.is_mid_word and self.last_word:
            candidate_words = candidate_clean.split()
            if candidate_words:
                first_cand_word = self._clean_word(candidate_words[0])
                clean_last = self._clean_word(self.last_word)

                if len(clean_last) >= 2 and len(first_cand_word) >= 2:
                    if first_cand_word.startswith(clean_last):
                        score += 3.0  # Strong prefix completion match
                    elif clean_last[:2] == first_cand_word[:2]:
                        # Shared 2-char prefix but doesn't start with last word -> discard (Rating: 0)
                        return 0.0
                    else:
                        # No prefix match at all when in middle of typing a word
                        score -= 2.0
                elif clean_last:
                    if first_cand_word.startswith(clean_last):
                        score += 1.5

        # Rule 4: Length and complexity balance
        word_count = len(candidate_clean.split())

        if word_count == 1:
            score += 1.0
        elif 2 <= word_count <= 15:
            score += 1.5
        elif 15 < word_count <= 25:
            score += 1.0
        elif word_count > 25:
            return 0.0

        # Rule 5: Coherence & Grammar checks (Avoid duplicate question/conjunction structures)
        text_lower = self.raw_text.lower()
        cand_lower = candidate_clean.lower()
        question_words = [
            "who",
            "what",
            "where",
            "why",
            "how",
            "when",
            "which",
            "whose",
        ]
        text_words_all = text_lower.split()
        cand_words_all = cand_lower.split()
        if text_words_all and cand_words_all:
            first_text_word = text_words_all[0]
            first_cand_word = re.sub(r"[^a-z]", "", cand_words_all[0])
            if first_text_word in question_words:
                if any(first_cand_word.startswith(q) for q in question_words):
                    return 0.0  # Grammatically incoherent duplication of question structure

        # Rule 6: Human-likeness scoring
        ai_words = [
            "therefore",
            "moreover",
            "however",
            "furthermore",
            "additionally",
            "consequently",
        ]

        slang_words = [
            "bro",
            "yeah",
            "nah",
            "lol",
            "btw",
        ]

        casual_inputs = [
            "bro",
            "lol",
            "btw",
            "hey",
            "yo",
        ]

        cand_lower = candidate_clean.lower()

        for word in ai_words:
            if word in cand_lower:
                score -= 2

        # Reward slang only when the user is casual
        user_words = self.raw_text.lower().split()

        if any(word in user_words for word in casual_inputs):
            for word in slang_words:
                if word in cand_lower:
                    score += 1

        return score

    def _clean_word(self, word: str) -> str:
        w = word.lower()
        w = re.sub(r"'(s|re|m|ve|ll|d)$", "", w)
        w = re.sub(r"[^a-z0-9]", "", w)
        return w

    def _has_duplicate_phrases(self, candidate: str) -> bool:
        def get_clean_words(t):
            return [re.sub(r"[^a-z0-9]", "", w.lower()) for w in t.split() if w.strip()]

        cand_words = get_clean_words(candidate)

        # 1. Check for consecutive word duplication (e.g., "prime prime")
        for i in range(len(cand_words) - 1):
            if cand_words[i] == cand_words[i + 1]:
                return True

        # 2. Check for duplicate 2-word phrases within the candidate itself (to avoid loop rambling)
        seen_phrases = set()
        for i in range(len(cand_words) - 1):
            phrase = (cand_words[i], cand_words[i + 1])
            if phrase in seen_phrases:
                return True
            seen_phrases.add(phrase)

        return False


async def get_completion_list(text: str, context: list[str]) -> List[str]:

    # Context Memory
    context_text = "\n".join(context[-5:])

    intent = detect_intent(text)

    current_date = datetime.date.today()
    date_str = current_date.strftime("%B %d, %Y")
    current_year = current_date.year

    prompt_template = f"""
    Intent: {intent}

    Conversation Context:
    {context_text}

    Adjust completion style:
    - casual: use natural conversational language and slang
    - email: use professional wording
    - question: complete naturally with short answers
    - general: normal autocomplete

    You are an autocomplete writing assistant. Complete the input text. Do not explain the word.
Rules:
- Only provide autocomplete completions separated by "|".
- Do NOT reply as a chatbot. Do NOT say "How can I help you".
- If the input has spelling or grammar mistakes, output the full grammatically corrected sentence starting from the first word.
- For greeting expressions, complete the greeting and provide warm, expressive 2 to 3 lines long follow-up messages (around 15 to 20 words) in the suggestions, wishing the recipient the best.
- Ensure the suggestions are grammatically correct and make complete sense.

Today's Date: {date_str}

Input: happy marriege
Output: Happy marriage anniversary! Wishing you both a lifetime of love, joy, and happiness together. | Happy marriage anniversary! Congratulations on your special day. May your love grow stronger each year. | Happy marriage life to you! Wishing you a wonderful journey as you build your new life together.

Input: happy marriege anniversary
Output: Happy marriage anniversary! Wishing you both a lifetime of love, joy, and happiness together. | Happy marriage anniversary! Congratulations on your special day. May your love grow stronger each year. | Happy marriage anniversary! Wishing you both a lifetime of happiness, laughter, and beautiful memories.

Input: bro
Output: what's up | where you at | how you been

Input: ngl
Output: this is crazy | i didn't expect that

Input: lol
Output: that's funny | i know right

Input: btw
Output: i forgot to tell you

Input: spo
Output: sports | spotify | spoon | spoken | spoke | sponsorship

Input: comput
Output: computers | computer science | computer hardware

Input: amazo
Output: amazon | amazon.com | amazon prime

Input: pro
Output: programming | project | professional | process | product

Input: trans
Output: transport | translation | transition | transfer

Input: hell
Output: hello | hello there | helicopter | Hellenic

Input: hello
Output: hello there | hello everyone | hello world

Input: hi
Output: how are you? | hope you are doing well | how is it going?

Input: Where is the 
Output: nearest station? | bathroom? | nearest hotel?

Input: who is
Output: the president? | the author of | calling?

Input: who is the
Output: prime minister? | president of? | person in charge?

Input: what is
Output: the capital of | your favorite | happening today?

Input: how are you? 
Output: hope you are doing well. | did you get my email? | I wanted to ask you

Input: google 
Output: google search | google maps directions | google drive login

Input: python
Output: python programming | python tutorial | python code

Input: there is a leave on 13 june
Output: {current_year} | {current_year} due to holiday | {current_year} for family event

Input: {{text}}
Output:"""

    response = await http_client.post(
        OLLAMA_URL,
        json={
            "model": MODEL_NAME,
            "prompt": prompt_template.format(text=text),
            "stream": False,
            "options": {
                "num_predict": 80,
                "temperature": 0.0,
                "stop": ["\n", "Input:"],
            },
        },
        timeout=15,
    )

    response.raise_for_status()

    data = response.json()

    raw_response = data["response"].strip()

    # Parse candidate thoughts
    candidates = []
    for line in raw_response.split("|"):
        cleaned = line.strip().lstrip("0123456789.-*• ").strip("\"': ")
        if not cleaned:
            continue
        # Stop over-completion
        words = cleaned.split()
        if len(words) > 25:
            cleaned = " ".join(words[:25])
        if cleaned and cleaned.lower() != text.strip().lower():
            candidates.append(cleaned)

    # Evaluate and score candidates using the Tree of Thoughts (ToT) logic
    tot = AutocompleteToT(text)
    scored_candidates = []
    for cand in candidates:
        score = tot.evaluate_thought(cand)
        if score > 0:
            scored_candidates.append((cand, score))

    # Sort candidates by ToT score descending
    scored_candidates.sort(
        key=lambda x: x[1],
        reverse=True,
    )

    # Remove very similar suggestions
    final_candidates = []

    for cand, score in scored_candidates:
        duplicate = False
        for existing in final_candidates:
            if is_similar(cand, existing):
                duplicate = True
                break
        if not duplicate:
            final_candidates.append(cand)

    return final_candidates[:3]


async def get_completion(
    text: str,
) -> str:

    prompt = f"""
You are an autocomplete engine.

Rules:
- Continue the text.
- Maximum 10 words.
- No explanations.
- Return only completion.

Input:
{text}
"""

    async with httpx.AsyncClient() as client:

        response = await client.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "prompt": prompt,
                "stream": False,
            },
            timeout=60,
        )

        response.raise_for_status()

        data = response.json()

        return data["response"].strip()


async def stream_completion(
    text: str,
):

    prompt = f"""
You are an autocomplete engine.

Continue:

{text}
"""

    async with httpx.AsyncClient(
        timeout=None,
    ) as client:

        async with client.stream(
            "POST",
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "prompt": prompt,
                "stream": True,
            },
        ) as response:

            async for line in response.aiter_lines():

                if not line:
                    continue

                try:
                    data = json.loads(
                        line,
                    )

                    token = data.get(
                        "response",
                        "",
                    )

                    yield token

                except Exception:
                    continue


async def correct_and_complete(
    text: str,
) -> str:
    prompt = f"""You are a writing assistant. Correct any spelling or grammatical mistakes in the input text, and complete it into a single clean, natural, and coherent sentence.
Do not write any introduction, explanation, or chatbot responses. Just return the corrected and completed sentence.

Input: I am going to
Output: I am going to the store to buy some groceries.

Input: comput
Output: Computers are essential tools in modern life.

Input: where is the bathro
Output: Where is the bathroom located in this building?

Input: {text}
Output:"""

    async with httpx.AsyncClient() as client:
        response = await client.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "num_predict": 40,
                    "temperature": 0.0,
                    "stop": ["\n", "Input:"],
                },
            },
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        return data["response"].strip()
