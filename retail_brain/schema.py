"""字段智能识别与映射。

零售/电商数据的列名千变万化（中文/英文/缩写），本模块通过别名词典把
真实列名映射到一组"标准字段"，让上层分析模块无需关心具体命名。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

# 标准字段 -> 可能的别名（小写匹配，去除空格/下划线后比较）
FIELD_ALIASES: dict[str, list[str]] = {
    # 标识类
    "sku": ["sku", "商品编码", "货号", "产品编码", "商品id", "productid", "itemid", "款号", "条码", "barcode"],
    "product_name": ["商品名称", "产品名称", "品名", "productname", "name", "title", "商品标题"],
    "category": ["类目", "品类", "分类", "category", "类别", "一级类目", "商品类目", "产品类别"],
    "brand": ["品牌", "brand"],
    # 时间类
    "date": ["日期", "date", "订单日期", "下单日期", "交易日期", "时间", "datetime", "下单时间", "支付时间", "statdate"],
    # 销售/交易类
    "order_id": ["订单id", "订单号", "orderid", "orderno", "订单编号", "交易号", "交易id"],
    "customer_id": ["客户id", "用户id", "会员id", "customerid", "userid", "buyerid", "买家id", "客户编号", "会员编号"],
    "qty": ["数量", "销量", "销售数量", "qty", "quantity", "件数", "成交件数", "购买数量"],
    "amount": ["金额", "销售额", "销售金额", "成交金额", "amount", "gmv", "实付金额", "支付金额", "订单金额", "销售收入"],
    "price": ["单价", "价格", "price", "售价", "成交价", "吊牌价"],
    "cost": ["成本", "成本价", "cost", "进价", "采购价", "成本金额"],
    "discount": ["折扣", "优惠", "discount", "优惠金额", "折扣金额"],
    # 库存类
    "stock": ["库存", "库存量", "现有库存", "stock", "inventory", "可用库存", "结存", "期末库存"],
    "warehouse": ["仓库", "warehouse", "仓库名称", "库位", "发货仓"],
    # 渠道/门店
    "channel": ["渠道", "channel", "销售渠道", "平台", "platform", "来源"],
    "store": ["门店", "店铺", "store", "shop", "门店名称", "店铺名称", "网店"],
    "region": ["地区", "区域", "region", "省份", "城市", "area", "大区"],
    # 用户行为/营销
    "visitors": ["访客数", "uv", "visitors", "访客", "浏览量", "pv"],
    "is_member": ["是否会员", "会员标识", "ismember"],
    "campaign": ["活动", "campaign", "活动名称", "营销活动"],
    "coupon": ["优惠券", "coupon", "券", "卡券"],
}


def _normalize(s: str) -> str:
    """归一化列名：转小写、去空格/下划线/横线。"""
    return re.sub(r"[\s_\-/()（）]", "", str(s).strip().lower())


@dataclass
class SchemaMap:
    """一张表的字段映射结果。"""

    df_columns: list[str]
    mapping: dict[str, str] = field(default_factory=dict)  # 标准字段 -> 真实列名

    def has(self, *std_fields: str) -> bool:
        """是否包含全部指定标准字段。"""
        return all(f in self.mapping for f in std_fields)

    def col(self, std_field: str) -> str | None:
        """取标准字段对应的真实列名。"""
        return self.mapping.get(std_field)

    def __repr__(self) -> str:
        items = ", ".join(f"{k}→{v}" for k, v in self.mapping.items())
        return f"SchemaMap({items})"


def detect_schema(df: pd.DataFrame) -> SchemaMap:
    """识别 DataFrame 的字段，返回标准字段到真实列名的映射。"""
    norm_to_real = {_normalize(c): c for c in df.columns}
    mapping: dict[str, str] = {}

    for std_field, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            na = _normalize(alias)
            # 精确匹配优先
            if na in norm_to_real:
                mapping[std_field] = norm_to_real[na]
                break
        else:
            # 退化为包含匹配（如 "本月销售额" 含 "销售额"）
            for std_alias in FIELD_ALIASES[std_field]:
                na = _normalize(std_alias)
                for norm_col, real_col in norm_to_real.items():
                    if na and na in norm_col and std_field not in mapping:
                        mapping[std_field] = real_col
                        break
                if std_field in mapping:
                    break

    return SchemaMap(df_columns=list(df.columns), mapping=mapping)


def explain_schema(sm: SchemaMap) -> str:
    """生成人类可读的字段识别说明。"""
    if not sm.mapping:
        return "未能识别出任何标准字段。"
    lines = ["识别到的字段映射："]
    for std, real in sm.mapping.items():
        lines.append(f"  · {std:14s} ← 「{real}」")
    return "\n".join(lines)
