"""
Style fingerprinting — cluster analyzed songs by musical features.
Uses sklearn KMeans on feature vectors extracted from MIDI analyses.
"""
import json
import numpy as np
from pathlib import Path
from collections import Counter
from typing import Optional


# Feature extraction from analysis dicts
def _extract_features(analysis_dict: dict) -> Optional[np.ndarray]:
    """Extract a fixed-size feature vector from a cached analysis."""
    try:
        tempo = float(analysis_dict.get("tempo_bpm", 120))
        density = float(analysis_dict.get("note_density", 2))
        duration = float(analysis_dict.get("duration_seconds", 60))
        num_instruments = len(analysis_dict.get("instruments", []))

        # Key as pitch class (0-11)
        key_str = analysis_dict.get("estimated_key", "C major")
        key_note = key_str.split()[0] if key_str else "C"
        note_map = {"C":0,"C#":1,"D":2,"D#":3,"E":4,"F":5,
                    "F#":6,"G":7,"G#":8,"A":9,"A#":10,"B":11}
        key_pc = note_map.get(key_note, 0)
        is_minor = 1.0 if "minor" in key_str.lower() else 0.0

        # Chord complexity: number of unique chords
        chords = analysis_dict.get("chord_progression", [])
        unique_chords = len(set(c.get("symbol", "") for c in chords))
        chord_count = len(chords)

        # Pitch range stats
        pitch_ranges = [inst.get("pitch_range", [60, 72])
                        for inst in analysis_dict.get("instruments", [])]
        avg_range = np.mean([hi - lo for lo, hi in pitch_ranges]) if pitch_ranges else 12

        # Has drums?
        has_drums = 1.0 if any(inst.get("is_drum", False)
                               for inst in analysis_dict.get("instruments", [])) else 0.0

        return np.array([
            tempo / 200.0,           # normalized tempo
            density / 10.0,          # normalized density
            min(duration, 300) / 300, # normalized duration
            num_instruments / 16.0,
            key_pc / 12.0,
            is_minor,
            unique_chords / 20.0,
            chord_count / 100.0,
            avg_range / 48.0,
            has_drums,
        ], dtype=np.float32)
    except Exception:
        return None


STYLE_LABELS = {
    0: "Ambient / Slow",
    1: "Pop / Moderate",
    2: "Energetic / Complex",
    3: "Jazz / Rich Harmony",
    4: "Simple / Minimal",
}


class StyleAnalyzer:
    """Cluster songs by musical features and identify styles."""

    def __init__(self, n_clusters: int = 5):
        self.n_clusters = n_clusters
        self.model = None
        self.features = []
        self.labels = []
        self.filenames = []

    def load_analyses(self, cache_dir: str = None):
        """Load all cached analyses and extract features."""
        if cache_dir is None:
            cache_dir = str(Path(__file__).resolve().parent.parent
                           / "data" / "analysis_cache")
        cache_path = Path(cache_dir)
        if not cache_path.exists():
            return

        self.features = []
        self.filenames = []

        for f in cache_path.glob("*.json"):
            if f.name == "markov_model.json":
                continue
            try:
                data = json.loads(f.read_text())
                feat = _extract_features(data)
                if feat is not None:
                    self.features.append(feat)
                    self.filenames.append(data.get("filepath", f.stem))
            except Exception:
                continue

    def cluster(self):
        """Run KMeans clustering on loaded features."""
        if len(self.features) < self.n_clusters:
            self.labels = list(range(len(self.features)))
            return

        from sklearn.cluster import KMeans
        X = np.array(self.features)
        k = min(self.n_clusters, len(X))
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        self.labels = km.fit_predict(X).tolist()
        self.model = km

    def get_clusters(self) -> dict[int, list[str]]:
        """Return {cluster_id: [filenames]}."""
        clusters = {}
        for i, label in enumerate(self.labels):
            clusters.setdefault(label, []).append(self.filenames[i])
        return clusters

    def get_style_summary(self) -> list[dict]:
        """Return summary of each cluster."""
        if not self.features:
            return []
        clusters = self.get_clusters()
        summaries = []
        for cid, files in sorted(clusters.items()):
            indices = [i for i, l in enumerate(self.labels) if l == cid]
            feats = np.array([self.features[i] for i in indices])
            avg = feats.mean(axis=0)
            summaries.append({
                "cluster": cid,
                "label": STYLE_LABELS.get(cid, f"Style {cid}"),
                "count": len(files),
                "avg_tempo": int(avg[0] * 200),
                "avg_density": round(avg[1] * 10, 1),
                "pct_minor": round(avg[5] * 100),
                "avg_unique_chords": int(avg[6] * 20),
                "files": files[:5],  # first 5 as examples
            })
        return summaries

    def classify(self, analysis_dict: dict) -> Optional[str]:
        """Classify a single song into a learned cluster."""
        if self.model is None:
            return None
        feat = _extract_features(analysis_dict)
        if feat is None:
            return None
        label = self.model.predict(feat.reshape(1, -1))[0]
        return STYLE_LABELS.get(label, f"Style {label}")
