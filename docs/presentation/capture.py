import sys, time
from playwright.sync_api import sync_playwright
URL="http://localhost:3100"; OUT="C:/Users/Deep/OneDrive/Desktop/SNH/causaltwin/docs/presentation/assets/"
views=["Data and discovery","Causal graph","Failure risk","What-if simulator","Recommendation","Verification","Evaluation","Limits and confidence"]
with sync_playwright() as p:
    b=p.chromium.launch()
    pg=b.new_page(viewport={"width":1600,"height":1000},device_scale_factor=2,reduced_motion="reduce")
    pg.goto(URL); pg.wait_for_timeout(4000)
    pg.screenshot(path=OUT+"raw_launch.png")
    for v in views:
        pg.get_by_role("button",name=v).first.click(); pg.wait_for_timeout(2500)
        pg.screenshot(path=OUT+"raw_"+v.split()[0].lower()+".png")
    b.close()
