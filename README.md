# Product data extraction with Python

**Sample project - fictional data**

![Cover](images/cover.png)

Collects product data from a web shop and writes a clean Excel file, a CSV file and a short report. The shop it reads is part of this project and fictional.

- [Excel file](output/products.xlsx) with all products, a summary and a list of rows to check
- [Report](output/REPORT.md)

## What it handles
- List pages with a "next" link, and one page per product
- Two number formats: `$1,234.50` and `1 234,50 USD`
- Sold out items, missing prices and a product listed twice
- Slow or failing pages, with a few retries

Missing values stay empty and are listed for a check. Nothing is guessed.

## Fair use
The script follows `robots.txt`, waits between requests and stays on one host. Before using something like this on a website, read its terms and ask for permission or an API.

## Run it
```
pip install -r requirements.txt
python extract.py --demo
python -m unittest
```
`make_site.py` builds the sample shop. The tests compare every value with the source data of the shop: 40 products, all fields equal.

## Screenshots
<img src="images/1_sample_shop.png" alt="Sample shop">

<img src="images/2_excel_products.png" alt="Excel products">

<img src="images/3_excel_summary.png" alt="Excel summary">

---
Made by Mahmudul Alam, Data, Excel & Automation Specialist | Web Developer. More samples: [portfolio](https://github.com/Chand-01/portfolio)
