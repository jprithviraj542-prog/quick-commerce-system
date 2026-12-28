# Product image audit

Each of the 59 products has its own photo. The title of every source photo was read and the final cropped picture was looked at before it was accepted.

| Status | Products | Meaning |
|---|---|---|
| Verified | 30 | The photo shows the item the product name describes |
| Similar product | 29 | Right kind of item, but the photo shows one brand, flavour or pack size that the product name does not give, or a different pack size. The product page tells the customer this |
| Missing | 0 | |

- Files are in `frontend/static/images/products/`, 600 x 600 WebP. The database column `products.image_path` holds the path and `products.image_status` the status (`verified` or `representative`).
- Before this change no product had a picture.
- Photos rejected after reading their titles include a chocolate-shaped notebook (Chocolate Bar), mandarins (Orange) and yellow split peas (Toor Dal).
- Photographers and licences are listed on the shop's Photo credits page and in `backend/data/catalog.json`.
- Brand names and packaging belong to their owners. Before using this shop commercially, replace the 29 similar-product photos with pictures of the stock you really sell.

| ID | Product | File | Status | What the photo shows | Source |
|---|---|---|---|---|---|
| 1 | Milk 1L | `1-milk-1l.webp` | Similar product | Glass bottle, size not shown on it | [source](https://commons.wikimedia.org/wiki/File:Dairy_Crest_Semi_Skimmed_Milk_Bottle.jpg) |
| 2 | Bread | `2-bread.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Tin_Loaf_-_one_slash_in_the_crust.jpg) |
| 3 | Apples 1kg | `3-apples-1kg.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Jab%C5%82ka_Gr%C3%B3jeckie.jpg) |
| 7 | Milk | `7-milk.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Buvol%C3%AD_ml%C3%A9ko.jpg) |
| 10 | Eggs | `10-eggs.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:6-Pack-Chicken-Eggs.jpg) |
| 11 | Rice 1kg | `11-rice-1kg.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Uncooked_ST25_rice_on_bamboo_surface.jpg) |
| 12 | Apple | `12-apple.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Wet_apple_isolated_on_white.jpg) |
| 13 | Banana | `13-banana.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Banana_%28white_background%29.jpg) |
| 15 | Tea 250g | `15-tea-250g.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Ceylon_black_tea_leaves.jpg) |
| 16 | Biscuits | `16-biscuits.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Biskuit_Marie_Regal.jpg) |
| 100017 | Amul Butter 100g | `100017-amul-butter-100g.webp` | Verified | Exact product | [source](https://world.openfoodfacts.org/product/8901262010016) |
| 100018 | Paneer 200g | `100018-paneer-200g.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Surati_Paneer.jpg) |
| 100019 | Curd 400g | `100019-curd-400g.webp` | Similar product | Nandini curd / Nandini | [source](https://world.openfoodfacts.org/product/8906036673510) |
| 100020 | Cheese Slices | `100020-cheese-slices.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Emmental_slices.jpg) |
| 100021 | Brown Bread | `100021-brown-bread.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Vegan_Nine_Grain_Whole_Wheat_Bread.jpg) |
| 100022 | Pav 6 pcs | `100022-pav-6-pcs.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Pav_Bread.jpg) |
| 100023 | Cake Rusk | `100023-cake-rusk.webp` | Similar product | KCB cake rusk | [source](https://world.openfoodfacts.org/product/0812042004430) |
| 100024 | Banana 1 dozen | `100024-banana-1-dozen.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Bananas_white_background_DS.jpg) |
| 100025 | Mango 1kg | `100025-mango-1kg.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Anwar_Ratole.JPG) |
| 100026 | Orange 1kg | `100026-orange-1kg.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Citrus_sinensis.jpg) |
| 100027 | Grapes 500g | `100027-grapes-500g.webp` | Verified | Shows this item | [source](https://www.rawpixel.com/image/5919560/photo-image-public-domain-plant-green) |
| 100028 | Papaya | `100028-papaya.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Brassicales_-_Carica_papaya_-_5.jpg) |
| 100029 | Tomato 1kg | `100029-tomato-1kg.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:A_Tomato.jpg) |
| 100030 | Onion 1kg | `100030-onion-1kg.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Chuvannulli.jpg) |
| 100031 | Potato 1kg | `100031-potato-1kg.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Potatoes_2.jpg) |
| 100032 | Carrot 500g | `100032-carrot-500g.webp` | Verified | Shows this item | [source](https://www.rawpixel.com/image/5914574/free-carrot-image-public-domain-food-cc0-photo) |
| 100033 | Spinach Bunch | `100033-spinach-bunch.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Cal_Mart_spinach_bun_%2833511606462%29.jpg) |
| 100034 | Cucumber 500g | `100034-cucumber-500g.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:0106_komkommer_sealed.jpg) |
| 100035 | Atta 5kg | `100035-atta-5kg.webp` | Similar product | Aashirvaad whole wheat atta / aashirvaad / 1kg | [source](https://world.openfoodfacts.org/product/8901725121143) |
| 100036 | Basmati Rice 1kg | `100036-basmati-rice-1kg.webp` | Similar product | India Gate Basmati Rice Dubar / India Gate / 1 kg | [source](https://world.openfoodfacts.org/product/0690225101134) |
| 100037 | Toor Dal 1kg | `100037-toor-dal-1kg.webp` | Similar product | Packet labelled Toor Daal 1 kg | [source](https://world.openfoodfacts.org/product/0746935885595) |
| 100038 | Sugar 1kg | `100038-sugar-1kg.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Kristalsuiker.jpg) |
| 100039 | Salt 1kg | `100039-salt-1kg.webp` | Similar product | Tata Salt / Tata / 1 kg | [source](https://world.openfoodfacts.org/product/8904043901015) |
| 100040 | Sunflower Oil 1L | `100040-sunflower-oil-1l.webp` | Similar product | Fortune Sunlite Refined Sunflower Oil | [source](https://world.openfoodfacts.org/product/8906007280272) |
| 100041 | Tea Powder 250g | `100041-tea-powder-250g.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:CTC_tea.jpg) |
| 100042 | Coffee 100g | `100042-coffee-100g.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Kaffee.loesl.JPG) |
| 100043 | Turmeric Powder 100g | `100043-turmeric-powder-100g.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:Turmeric_Powder.jpg) |
| 100044 | Maggi Noodles 4 pack | `100044-maggi-noodles-4-pack.webp` | Similar product | Single 70 g pack; the product is a pack of 4 | [source](https://world.openfoodfacts.org/product/8901058023800) |
| 100045 | Lays Chips | `100045-lays-chips.webp` | Similar product | Lay's Magic Masala; the product name gives no flavour | [source](https://world.openfoodfacts.org/product/8901491502023) |
| 100046 | Parle-G Biscuits | `100046-parle-g-biscuits.webp` | Similar product | Correct brand; pack size may differ | [source](https://world.openfoodfacts.org/product/0723246187013) |
| 100047 | Good Day Cookies | `100047-good-day-cookies.webp` | Similar product | Correct brand, cashew cookies; pack size may differ | [source](https://world.openfoodfacts.org/product/8901063092853) |
| 100048 | Namkeen Mixture 200g | `100048-namkeen-mixture-200g.webp` | Similar product | Haldiram's mixture, 200 g pack | [source](https://world.openfoodfacts.org/product/8904004400939) |
| 100049 | Chocolate Bar | `100049-chocolate-bar.webp` | Similar product | Amul Dark Chocolate / Amul / 40g | [source](https://world.openfoodfacts.org/product/8901262070454) |
| 100050 | Cola 750ml | `100050-cola-750ml.webp` | Similar product | Thums Up shown; the product name gives no brand | [source](https://world.openfoodfacts.org/product/8901764042911) |
| 100051 | Orange Juice 1L | `100051-orange-juice-1l.webp` | Similar product | Real Activ orange juice, 1 L pack | [source](https://world.openfoodfacts.org/product/8901888005397) |
| 100052 | Mineral Water 1L | `100052-mineral-water-1l.webp` | Similar product | Kinley water, 1 L bottle | [source](https://world.openfoodfacts.org/product/8901764082405) |
| 100053 | Lassi 200ml | `100053-lassi-200ml.webp` | Similar product | Amul Lassi, 200 ml pack | [source](https://world.openfoodfacts.org/product/8901262200189) |
| 100054 | Energy Drink | `100054-energy-drink.webp` | Similar product | Red Bull Energy Drink / Red Bull / 250 ml | [source](https://world.openfoodfacts.org/product/90162602) |
| 100055 | Soap Bar | `100055-soap-bar.webp` | Similar product | Dove beauty bar, 100 g | [source](https://world.openbeautyfacts.org/product/8717163607268) |
| 100056 | Shampoo 180ml | `100056-shampoo-180ml.webp` | Similar product | Polish brand (Ziaja) | [source](https://commons.wikimedia.org/wiki/File:2023_Szampon_przeciw%C5%82upie%C5%BCowy_Ziaja.jpg) |
| 100057 | Toothpaste 150g | `100057-toothpaste-150g.webp` | Similar product | Dabur Red toothpaste | [source](https://commons.wikimedia.org/wiki/File:23-red_tooth_paste1.jpg) |
| 100058 | Face Wash | `100058-face-wash.webp` | Similar product | Purifying Neem Face Wash / Himalaya / 150 ml | [source](https://world.openbeautyfacts.org/product/8901138511784) |
| 100059 | Deodorant | `100059-deodorant.webp` | Similar product | Dove deodorant spray, 150 ml | [source](https://commons.wikimedia.org/wiki/File:Dove150mlBeautyFinish.jpg) |
| 100060 | Dishwash Liquid 500ml | `100060-dishwash-liquid-500ml.webp` | Similar product | European brand, 500 ml pack | [source](https://world.openproductsfacts.org/product/3560071197292) |
| 100061 | Detergent Powder 1kg | `100061-detergent-powder-1kg.webp` | Similar product | Ariel, European pack | [source](https://world.openproductsfacts.org/product/8001090282767) |
| 100062 | Floor Cleaner 1L | `100062-floor-cleaner-1l.webp` | Similar product | Dettol floor cleaner, 3 L pack | [source](https://world.openproductsfacts.org/product/6295120040294) |
| 100063 | Garbage Bags | `100063-garbage-bags.webp` | Similar product | Spanish brand | [source](https://world.openproductsfacts.org/product/2000000117276) |
| 100064 | Tissue Roll | `100064-tissue-roll.webp` | Verified | Shows this item | [source](https://commons.wikimedia.org/wiki/File:A_Roll_of_Toilet_Paper.JPG) |
| 100065 | Matchbox Pack | `100065-matchbox-pack.webp` | Similar product | Old Dutch match pack | [source](https://commons.wikimedia.org/wiki/File:Co-Op_lucifers_pak_pic1.JPG) |
