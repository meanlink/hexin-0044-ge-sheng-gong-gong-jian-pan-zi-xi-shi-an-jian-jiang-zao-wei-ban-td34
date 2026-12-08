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


def estimate(model, width, height, angle):
    return round(min(30.0, max(0.0, float(model.predict([[width, height, angle]])[0]))), 5)
