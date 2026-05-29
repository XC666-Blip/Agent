"""生成示例零售/电商数据集到 raw_data/，用于演示和测试 retail_brain。"""

from pathlib import Path

import numpy as np
import pandas as pd

np.random.seed(7)
OUT = Path("raw_data")
OUT.mkdir(exist_ok=True)

# ---- 商品主数据 ----
categories = {
    "手机数码": ["智能手机", "蓝牙耳机", "充电宝", "数据线", "平板电脑"],
    "服装鞋包": ["休闲T恤", "运动鞋", "牛仔裤", "双肩包", "连衣裙"],
    "家居百货": ["四件套", "收纳箱", "保温杯", "台灯", "拖鞋"],
    "美妆个护": ["面膜", "口红", "洗发水", "香水", "防晒霜"],
    "食品生鲜": ["坚果礼盒", "进口零食", "速溶咖啡", "牛奶", "饼干"],
}
products = []
sku_id = 1000
for cat, names in categories.items():
    for name in names:
        sku_id += 1
        base_price = round(np.random.uniform(20, 3000), 2)
        cost = round(base_price * np.random.uniform(0.4, 0.75), 2)
        products.append({
            "商品编码": f"SKU{sku_id}",
            "商品名称": name,
            "品类": cat,
            "吊牌价": base_price,
            "成本价": cost,
        })
prod_df = pd.DataFrame(products)
prod_df.to_csv(OUT / "商品主数据.csv", index=False, encoding="utf-8-sig")

# ---- 订单明细（含日期、渠道、门店、地区、会员、优惠券、活动）----
channels = ["天猫", "京东", "抖音", "线下门店", "小程序"]
stores = ["旗舰店", "北京朝阳店", "上海徐汇店", "广州天河店", "成都春熙店"]
regions = ["华东", "华北", "华南", "西南", "华中"]
campaigns = ["618大促", "日常", "新品首发", "周末闪购", "会员日"]

n_orders = 3000
rows = []
order_no = 50000
dates = pd.date_range("2024-01-01", "2024-06-30")
for _ in range(n_orders):
    order_no += 1
    n_items = np.random.choice([1, 1, 1, 2, 2, 3], 1)[0]
    cust_id = f"C{np.random.randint(1, 800):04d}"
    date = np.random.choice(dates)
    channel = np.random.choice(channels)
    store = np.random.choice(stores)
    region = np.random.choice(regions)
    campaign = np.random.choice(campaigns, p=[0.15, 0.5, 0.1, 0.15, 0.1])
    has_coupon = np.random.random() < 0.3
    for _ in range(n_items):
        p = prod_df.sample(1).iloc[0]
        qty = np.random.randint(1, 5)
        price = round(p["吊牌价"] * np.random.uniform(0.7, 1.0), 2)
        discount = round(price * qty * np.random.uniform(0.05, 0.3), 2) if has_coupon else 0.0
        amount = round(price * qty - discount, 2)
        rows.append({
            "订单号": f"D{order_no}",
            "下单日期": pd.Timestamp(date).strftime("%Y-%m-%d"),
            "客户ID": cust_id,
            "商品编码": p["商品编码"],
            "商品名称": p["商品名称"],
            "品类": p["品类"],
            "销售渠道": channel,
            "门店": store,
            "地区": region,
            "营销活动": campaign,
            "优惠券": "满200减30" if has_coupon else "",
            "数量": qty,
            "单价": price,
            "优惠金额": discount,
            "实付金额": amount,
            "成本价": p["成本价"],
        })
orders_df = pd.DataFrame(rows)
orders_df.to_csv(OUT / "订单明细.csv", index=False, encoding="utf-8-sig")

# ---- 库存表 ----
inv_rows = []
warehouses = ["华东仓", "华北仓", "华南仓"]
# 基于销量制造合理的库存（有的积压有的缺货）
sold = orders_df.groupby("商品编码")["数量"].sum()
for _, p in prod_df.iterrows():
    sku = p["商品编码"]
    s = int(sold.get(sku, 0))
    # 随机制造积压(库存远大于销量) / 缺货(库存很低)
    scenario = np.random.choice(["normal", "overstock", "understock", "dead"], p=[0.5, 0.2, 0.2, 0.1])
    if scenario == "overstock":
        stock = int(s * np.random.uniform(3, 6)) + 50
    elif scenario == "understock":
        stock = int(s * np.random.uniform(0.05, 0.2))
    elif scenario == "dead":
        stock = np.random.randint(20, 100)  # 有库存
    else:
        stock = int(s * np.random.uniform(0.8, 1.5)) + 10
    inv_rows.append({
        "商品编码": sku,
        "商品名称": p["商品名称"],
        "仓库": np.random.choice(warehouses),
        "现有库存": max(stock, 0),
        "成本价": p["成本价"],
    })
inv_df = pd.DataFrame(inv_rows)
inv_df.to_csv(OUT / "库存表.csv", index=False, encoding="utf-8-sig")

print("✅ 已生成示例数据到 raw_data/：")
print(f"  - 商品主数据.csv  ({len(prod_df)} 行)")
print(f"  - 订单明细.csv    ({len(orders_df)} 行)")
print(f"  - 库存表.csv      ({len(inv_df)} 行)")
