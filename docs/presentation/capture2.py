from playwright.sync_api import sync_playwright
URL="http://localhost:3100"; OUT="C:/Users/Deep/OneDrive/Desktop/SNH/causaltwin/docs/presentation/assets/"
HIDE="nextjs-portal,[data-nextjs-dev-tools-button]{display:none!important}"
with sync_playwright() as p:
    b=p.chromium.launch()
    pg=b.new_page(viewport={"width":1600,"height":1000},device_scale_factor=2,reduced_motion="reduce")
    pg.goto(URL); pg.wait_for_timeout(4000); pg.add_style_tag(content=HIDE)
    def go(n): pg.get_by_role("button",name=n).first.click(); pg.wait_for_timeout(2000)
    go("Recommendation")
    pg.get_by_role("button",name="Find the smallest fix").click(); pg.wait_for_timeout(25000)
    pg.screenshot(path=OUT+"s_recommend.png")
    go("Verification")
    pg.get_by_role("button",name="Verify intervention").click(); pg.wait_for_timeout(20000)
    pg.screenshot(path=OUT+"s_verify.png")
    pg.mouse.wheel(0,900); pg.wait_for_timeout(1500); pg.screenshot(path=OUT+"s_verify2.png")
    go("What-if simulator"); pg.wait_for_timeout(3000); pg.screenshot(path=OUT+"s_whatif.png")
    go("Limits and confidence"); pg.wait_for_timeout(3000); pg.screenshot(path=OUT+"s_limits.png")
    go("Causal graph"); pg.wait_for_timeout(2500); pg.screenshot(path=OUT+"s_graph.png")
    go("Failure risk"); pg.wait_for_timeout(2500); pg.screenshot(path=OUT+"s_risk.png")
    go("Evaluation"); pg.wait_for_timeout(3000); pg.screenshot(path=OUT+"s_eval.png")
    b.close()
