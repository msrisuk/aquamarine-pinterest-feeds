# Aquamarine Pinterest feeds

Builds two Pinterest catalog feeds from https://www.swimaquamarine.com every day:

- `feeds/feed_vn_vnd.csv` – Vietnam market, VND prices
- `feeds/feed_us_usd.csv` – United States market, USD prices

Prices are read from each product page as shown to a Vietnam visitor, so they match the site.

## How it runs
GitHub Actions runs `build_feeds.py` daily (workflow "Update Pinterest feeds") and commits the CSVs.
To run it now: **Actions → Update Pinterest feeds → Run workflow**.
If prices can't be read for more than 20% of products, the run fails and the old feeds are kept.

## Feed addresses for Pinterest
- https://raw.githubusercontent.com/msrisuk/aquamarine-pinterest-feeds/main/feeds/feed_vn_vnd.csv
- https://raw.githubusercontent.com/msrisuk/aquamarine-pinterest-feeds/main/feeds/feed_us_usd.csv

## Notes
- Variants priced differently from the product's main price are skipped (the page shows one price).
- Kids items (title/type/tags mention kid, girl, boy, baby…) get age_group "kids".
- No passwords, tokens or API keys are used.
