"""Verifica os cartões renderizados contra as duas páginas retornadas pela API."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from tests.browser_network import hold_next


def verify_dictionary(page):
    selector = page.get_by_role("combobox")
    headings = page.locator(".word h3")
    cards = page.locator(".word")

    def select_page(level, offset):
        def matches(response):
            url = urlsplit(response.url)
            params = parse_qs(url.query)
            return (
                url.path == "/api/words"
                and params.get("level") == [str(level)]
                and params.get("offset") == [str(offset)]
            )

        with page.expect_response(matches) as result:
            if offset:
                page.get_by_role("button", name="Próxima página").click()
            else:
                selector.select_option(str(level))
        rows = result.value.json()
        assert rows and all(row["level"] == level for row in rows)
        expect(headings).to_have_text([f'{row["hanzi"]} {row["pinyin"]}' for row in rows])
        expect(cards.filter(has_text=f"HSK {level} ·")).to_have_count(len(rows))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
            f"Rolagem horizontal, HSK {level}, offset {offset}, largura {page.viewport_size['width']} px"
        )
        return {row["id"] for row in rows}

    for width in (1120, 390):
        page.set_viewport_size({"width": width, "height": 844})
        page.get_by_role("button", name="Vocabulário", exact=True).click()
        page.get_by_label("Hanzi ou pinyin").fill("")
        for level in range(1, 7):
            first = select_page(level, 0)
            second = select_page(level, 30)
            assert len(first) == len(second) == 30 and first.isdisjoint(second)
        release = hold_next(page, "**/api/words?*level=2")
        selector.select_option("2")
        page.wait_for_function("window.pendingResponse === true")
        select_page(6, 0)
        release()
        expect(selector).to_have_value("6")
        expect(cards).to_have_count(30)
        expect(cards.filter(has_text="HSK 6 ·")).to_have_count(30)
        page.get_by_role("button", name="Meu estudo").click()
    print("Chrome: HSK 1–6, duas páginas por nível e resposta do HSK 2 após HSK 6 em 1120/390 px.")
