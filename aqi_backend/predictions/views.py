import json, os
from pathlib import Path
import pandas as pd
from django.http import JsonResponse
from django.shortcuts import render

ROOT = Path(os.environ.get("AQI_ROOT", Path(__file__).resolve().parents[2]))
EXP = ROOT / "powerbi_exports"
daily = pd.read_csv(EXP / "daily_city_summary.csv", parse_dates=["date"])
hourly = pd.read_csv(EXP / "hourly_pattern.csv")
pred = pd.read_csv(EXP / "predictions_actual_vs_forecast.csv")
try:
    MODEL = json.loads((ROOT / "processed" / "model.json").read_text())
except FileNotFoundError:
    MODEL = None
FEATS = ["pm25", "pm25_lag_1h", "pm25_lag_24h", "pm25_rolling_24h_avg", "hour", "day_of_week", "is_weekend"]

def _table(t):
    return {str(c): [None if pd.isna(v) else round(float(v), 2) for v in t[c]] for c in t.columns}

def dashboard(request):
    return render(request, "predictions/dashboard.html")

def cities(request):
    g = daily.groupby("city")["avg_pm25"].agg(["mean", "count"]).sort_values("mean", ascending=False)
    return JsonResponse([{"city": c, "mean": round(r["mean"], 2), "days": int(r["count"])} for c, r in g.iterrows()], safe=False)

def trend(request):
    t = daily.assign(month=daily["date"].dt.to_period("M").dt.to_timestamp()).pivot_table(index="month", columns="city", values="avg_pm25")
    return JsonResponse({"months": [d.strftime("%Y-%m") for d in t.index], "series": _table(t)})

def hourly_pattern(request):
    t = hourly.pivot_table(index="hour", columns="city", values="avg_pm25")
    return JsonResponse({"hours": [int(h) for h in t.index], "series": _table(t)})

def evaluate(request):
    city = request.GET.get("city")
    p = pred[pred["city"] == city] if city else pred
    if p.empty:
        return JsonResponse({"error": "unknown city"}, status=404)
    em, eb = p["actual_next_hour"] - p["predicted_next_hour"], p["actual_next_hour"] - p["current_pm25"]
    rmse = lambda e: round(float((e ** 2).mean() ** 0.5), 2)
    mae = lambda e: round(float(e.abs().mean()), 2)
    t = p.tail(300)
    return JsonResponse({"rows": len(p), "model": {"rmse": rmse(em), "mae": mae(em)}, "baseline": {"rmse": rmse(eb), "mae": mae(eb)},
                         "time": [str(x)[:16] for x in t["datetime_hour"]], "actual": list(t["actual_next_hour"]), "predicted": list(t["predicted_next_hour"])})

def predict(request):
    if MODEL is None:
        return JsonResponse({"error": "processed/model.json missing, run export_model_json.py"}, status=503)
    try:
        x = [float(request.GET[f]) for f in FEATS]
    except (KeyError, ValueError):
        return JsonResponse({"error": "numeric parameters needed: " + ", ".join(FEATS)}, status=400)
    city = request.GET.get("city", "")
    v = x + [1.0 if c == city else 0.0 for c in MODEL["labels"]]
    y = MODEL["intercept"] + sum(w * a for w, a in zip(MODEL["coef"], v))
    return JsonResponse({"city": city, "input_pm25": x[0], "predicted_next_hour_pm25": round(y, 2)})

CAT_EDGES = [12, 35.4, 55.4, 150.4, 250.4]

def categories(request):
    out = {}
    for c, g in daily.groupby("city"):
        n = [(g["avg_pm25"] <= e).sum() for e in CAT_EDGES] + [len(g)]
        cum = [0] + n
        out[c] = [round(100 * (cum[i + 1] - cum[i]) / len(g), 1) for i in range(6)]
    return JsonResponse(out)

def seasonality(request):
    t = daily.assign(m=daily["date"].dt.month).pivot_table(index="m", columns="city", values="avg_pm25")
    return JsonResponse({"months": [int(m) for m in t.index], "series": _table(t)})

def landing(request):
    return render(request, "predictions/landing.html")

from django.http import HttpResponse
from django.views.decorators.cache import cache_control

def healthz(request):
    return HttpResponse("ok")

# Data never changes while the app runs, so let browsers and CDNs reuse responses
for _n, _t in (("cities", 3600), ("trend", 3600), ("hourly_pattern", 3600), ("evaluate", 3600), ("categories", 3600), ("seasonality", 3600), ("landing", 300), ("dashboard", 300)):
    globals()[_n] = cache_control(public=True, max_age=_t)(globals()[_n])
