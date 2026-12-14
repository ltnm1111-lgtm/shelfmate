"""
Backtest du bao nhu cau - French Bakery Daily Sales (Kaggle: matthieugimbert/french-bakery-daily-sales)
Muc tieu: chung minh mo hinh du bao 7 ngay toi chinh xac hon cach "lam theo kinh nghiem",
va quy ra so banh hu / so lan het hang.

Cach test (walk-forward): moi thu Hai trong 13 tuan cuoi, chi dung du lieu TRUOC ngay do de du bao 7 ngay
tiep theo, roi so voi so ban thuc te. Giong het cach agent chay ngoai doi.
"""
import sys
import numpy as np
import pandas as pd
import lightgbm as lgb

PATH = sys.argv[1] if len(sys.argv) > 1 else "bakery.csv"
TOP_N = 10
TEST_WEEKS = 13

# ---------- 1. Chuan bi du lieu ----------
raw = pd.read_csv(PATH)
raw["date"] = pd.to_datetime(raw["date"])
raw = raw[raw["Quantity"] > 0]  # bo dong tra hang / am
EXCLUDE = ["COUPE"]  # COUPE gia 0,15 euro: phi cat lat banh, khong phai mon
top_items = raw[~raw["article"].isin(EXCLUDE)].groupby("article")["Quantity"].sum().nlargest(TOP_N).index.tolist()
daily = (raw[raw["article"].isin(top_items)]
         .groupby(["date", "article"])["Quantity"].sum().unstack(fill_value=0))
all_days = pd.date_range(daily.index.min(), daily.index.max())
open_days = set(daily.index)
daily = daily.reindex(all_days, fill_value=0)

df = daily.stack().rename("qty").reset_index()
df.columns = ["date", "item", "qty"]
df["closed"] = (~df["date"].isin(open_days)).astype(int)  # tiem dong cua: biet truoc

# Ngay le Phap 2021-2022 (biet truoc)
holidays = pd.to_datetime([
    "2021-01-01", "2021-04-05", "2021-05-01", "2021-05-08", "2021-05-13", "2021-05-24",
    "2021-07-14", "2021-08-15", "2021-11-01", "2021-11-11", "2021-12-25",
    "2022-01-01", "2022-04-18", "2022-05-01", "2022-05-08", "2022-05-26", "2022-06-06",
    "2022-07-14", "2022-08-15"])

df = df.sort_values(["item", "date"]).reset_index(drop=True)
df["dow"] = df["date"].dt.dayofweek
df["month"] = df["date"].dt.month
df["woy"] = df["date"].dt.isocalendar().week.astype(int)
df["dom"] = df["date"].dt.day
df["holiday"] = df["date"].isin(holidays).astype(int)
df["summer"] = df["month"].isin([7, 8]).astype(int)  # mua du lich - tiem o vung bien
df["item_code"] = df["item"].astype("category").cat.codes

g = df.groupby("item")["qty"]
# Chi dung lag >= 7 ngay -> du bao duoc truoc 1 tuan ma khong "nhin trom" tuong lai
for L in [7, 14, 21, 28, 364]:
    df[f"lag{L}"] = g.shift(L)
df["roll7"] = g.transform(lambda s: s.shift(7).rolling(7).mean())
df["roll28"] = g.transform(lambda s: s.shift(7).rolling(28).mean())
df["same_dow_mean4"] = df[["lag7", "lag14", "lag21", "lag28"]].mean(axis=1)

FEATS = ["item_code", "dow", "month", "woy", "dom", "holiday", "summer", "closed",
         "lag7", "lag14", "lag21", "lag28", "lag364", "roll7", "roll28", "same_dow_mean4"]

# ---------- 2. Walk-forward backtest ----------
last = df["date"].max()
first_origin = last - pd.Timedelta(weeks=TEST_WEEKS) + pd.Timedelta(days=1)
first_origin = first_origin + pd.Timedelta(days=(7 - first_origin.dayofweek) % 7)  # thu Hai
origins = pd.date_range(first_origin, last, freq="7D")

results = []
for o in origins:
    train = df[(df["date"] < o) & df["roll28"].notna()]
    test = df[(df["date"] >= o) & (df["date"] < o + pd.Timedelta(days=7))].copy()
    model = lgb.LGBMRegressor(n_estimators=400, learning_rate=0.03, num_leaves=31,
                              min_child_samples=20, subsample=0.8, subsample_freq=1,
                              colsample_bytree=0.8, objective="poisson", verbose=-1)
    model.fit(train[FEATS], train["qty"], categorical_feature=["item_code"])
    test["ai"] = model.predict(test[FEATS])
    # residual tren tap train (4 tuan cuoi) de tinh ton an toan
    recent = train[train["date"] >= o - pd.Timedelta(days=28)]
    resid = recent["qty"] - model.predict(recent[FEATS])
    test["ai_sd"] = test["item"].map(resid.groupby(recent["item"]).std())
    test["origin"] = o
    results.append(test)

res = pd.concat(results)
res = res[res["closed"] == 0]  # chi cham ngay mo cua
res["naive"] = res["lag7"]                 # "tuan truoc thu nay ban nhieu nay"
res["avg4"] = res["same_dow_mean4"]        # "trung binh 4 tuan cung thu"
for c in ["naive", "avg4", "ai"]:
    res[c] = res[c].clip(lower=0)

def wape(y, p):
    return np.abs(y - p).sum() / y.sum() * 100

print(f"Tap test: {res['date'].min().date()} -> {res['date'].max().date()}, "
      f"{res['date'].nunique()} ngay mo cua, {TOP_N} mon, {len(origins)} lan du bao (moi tuan)\n")
print("=== Sai so du bao (WAPE: lech bao nhieu % so voi so ban thuc te; cang thap cang tot) ===")
summary = {c: wape(res["qty"], res[c]) for c in ["naive", "avg4", "ai"]}
labels = {"naive": "Kinh nghiem: lay so tuan truoc", "avg4": "Trung binh 4 tuan cung thu",
          "ai": "Mo hinh AI (LightGBM)"}
for c, v in summary.items():
    print(f"  {labels[c]:<34} {v:5.1f}%   -> do chinh xac ~{100 - v:4.1f}%")

print("\n=== Theo tung mon ===")
per_item = res.groupby("item").apply(
    lambda d: pd.Series({"ban_tb_ngay": d["qty"].mean(),
                         "WAPE_kinh_nghiem": wape(d["qty"], d["naive"]),
                         "WAPE_AI": wape(d["qty"], d["ai"])}), include_groups=False)
print(per_item.round(1).sort_values("ban_tb_ngay", ascending=False).to_string())

# ---------- 3. Mo phong ton kho: nuong banh moi sang ----------
# Banh mi ban trong ngay: lam du -> bo (hu), lam thieu -> mat khach.
# Kinh nghiem: lam = so tuan truoc + 10%. AI: lam = du bao + 1.0 * do lech chuan (ton an toan).
res["plan_kn"] = np.ceil(res["naive"] * 1.10)
res["plan_ai"] = np.ceil(res["ai"] + 1.0 * res["ai_sd"].fillna(0))
print("\n=== Mo phong: moi sang nuong bao nhieu banh ===")
for name, col in [("Kinh nghiem (tuan truoc +10%)", "plan_kn"), ("AI (du bao + ton an toan)", "plan_ai")]:
    waste = (res[col] - res["qty"]).clip(lower=0).sum()
    short = (res["qty"] - res[col]).clip(lower=0).sum()
    stockout_days = ((res["qty"] > res[col]).groupby([res["date"], res["item"]]).any()).mean() * 100
    print(f"  {name:<32} banh du phai bo: {waste:7.0f} | khach mua hut: {short:6.0f} "
          f"| % ca (mon-ngay) bi het: {stockout_days:4.1f}%")

res.to_csv("backtest_results.csv", index=False)

# ---------- 4. Bieu do ----------
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
item = "TRADITIONAL BAGUETTE"
d = res[res["item"] == item].sort_values("date")
fig, axes = plt.subplots(2, 1, figsize=(12, 8), gridspec_kw={"height_ratios": [2, 1]})
ax = axes[0]
ax.plot(d["date"], d["qty"], color="#222", lw=2, label="Ban thuc te")
ax.plot(d["date"], d["naive"], color="#d98c2b", lw=1.3, ls="--", label=f"Kinh nghiem (WAPE {wape(d['qty'], d['naive']):.0f}%)")
ax.plot(d["date"], d["ai"], color="#2b6cd9", lw=1.8, label=f"AI (WAPE {wape(d['qty'], d['ai']):.0f}%)")
ax.set_title(f"{item}: du bao truoc 7 ngay vs ban thuc te (13 tuan cuoi, walk-forward)", loc="left")
ax.set_ylabel("So banh/ngay"); ax.legend(frameon=False); ax.grid(alpha=.25)
for s in ["top", "right"]: ax.spines[s].set_visible(False)
ax = axes[1]
names = [labels[c] for c in summary]
vals = list(summary.values())
bars = ax.barh(names, vals, color=["#d98c2b", "#c9a46b", "#2b6cd9"])
for b, v in zip(bars, vals):
    ax.text(v + 0.5, b.get_y() + b.get_height() / 2, f"{v:.1f}%", va="center")
ax.set_title(f"Sai so trung binh {TOP_N} mon ban chay (WAPE, cang thap cang tot)", loc="left")
ax.invert_yaxis(); ax.set_xlim(0, max(vals) * 1.2)
for s in ["top", "right"]: ax.spines[s].set_visible(False)
plt.tight_layout()
plt.savefig("backtest_chart.png", dpi=150)
print("\nDa luu backtest_results.csv va backtest_chart.png")
