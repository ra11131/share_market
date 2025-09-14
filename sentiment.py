from textblob import TextBlob
from typing import Dict

class Sentiment:
    def analyze(self, headline: str, summary: str = "") -> Dict:
        text = f"{headline}. {summary}".strip()
        if not text:
            return {'sentiment': 'Neutral', 'score': 0.0}
        blob = TextBlob(text)
        p = blob.sentiment.polarity
        if p > 0.2:
            s = 'Positive'
        elif p < -0.2:
            s = 'Negative'
        else:
            s = 'Neutral'
        return {'sentiment': s, 'score': p} 