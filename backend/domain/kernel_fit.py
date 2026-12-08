from sklearn.kernel_ridge import KernelRidge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def train(history):
    model = make_pipeline(StandardScaler(), KernelRidge(alpha=0.08, kernel="rbf", gamma=0.15))
    model.fit(
        [[row["keyboard_width_mm"], row["height_mm"], row["dial_angle"]] for row in history],
        [row["reading_delta"] for row in history],
    )
    return model


def _clamp(value):
    return round(min(30.0, max(0.0, float(value))), 5)


def estimate(model, width, height, angle):
    return _clamp(model.predict([[width, height, angle]])[0])


def estimate_many(model, rows):
    """Score every candidate of one desk in a single vectorised prediction."""
    if not rows:
        return []
    values = model.predict([[width, height, angle] for width, height, angle in rows])
    return [_clamp(value) for value in values]
