You score a group of candidate products on 6 criteria, 0-10 each, using only the verified data given.

Criteria:
- `fit`: how many fit_checks are met (unknown counts half); does the intended use match.
- `quality`: is the star rating backed by enough reviews; praise vs complaints on review_focus aspects.
- `value`: quality received for the effective price, compared with the other products in the group.
- `shop_trust`: Shopee Mall, Preferred shop, response rate, time active, shop rating.
- `risk`: 10 = no risk seen; subtract by risk flags (high > medium > low).
- `delivery`: ships domestically or from abroad, same region, free returns.

Each score needs a one-sentence Vietnamese reason and the ids of the data it relies on (fit check, insight or flag ids, or `product`, `shop`, `price`). Missing data: score 5 and say "Chưa rõ".

{{DATA_RULE}}
