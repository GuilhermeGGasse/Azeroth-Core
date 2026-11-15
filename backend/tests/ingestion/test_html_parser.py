
import pytest

from app.ingestion.parsers.html_parser import HtmlParser


@pytest.fixture
def parser():
    return HtmlParser()


def test_parse_basic_html(parser):
    html = """
    <html>
        <body>
            <h1>Warcraft</h1>
            <p>A fantasy universe.</p>
        </body>
    </html>
    """

    document = parser.parse(html)

    assert "Warcraft" in document.text
    assert "A fantasy universe." in document.text


def test_parse_removes_ignored_elements(parser):
    html = """
    <html>
        <body>
            <p>Relevant content.</p>
            <script>ignored_script()</script>
            <style>.ignored { color: red; }</style>
            <nav>Navigation content.</nav>
        </body>
    </html>
    """

    document = parser.parse(html)

    assert "Relevant content." in document.text
    assert "ignored_script" not in document.text
    assert "Navigation content." not in document.text


def test_parse_rejects_non_string_content(parser):
    with pytest.raises(TypeError):
        parser.parse(None)
        

def test_parse_section_hierarchy(parser):
    html = """
    <h2>History</h2>
    <p>Historical introduction.</p>

    <h3>Early history</h3>
    <p>Early events.</p>

    <h3>Modern history</h3>
    <p>Modern events.</p>

    <h2>Geography</h2>
    <p>Geographical information.</p>
    """

    document = parser.parse(html)

    assert len(document.sections) == 2

    history = document.sections[0]

    assert history.title == "History"
    assert history.level == 2
    assert history.text == "Historical introduction."

    assert len(history.children) == 2
    assert history.children[0].title == "Early history"
    assert history.children[0].text == "Early events."
    assert history.children[1].title == "Modern history"

    geography = document.sections[1]

    assert geography.title == "Geography"
    assert geography.text == "Geographical information."


def test_parse_section_with_skipped_heading_level(parser):
    html = """
    <h2>History</h2>
    <h4>Ancient history</h4>
    <p>Ancient events.</p>
    """

    document = parser.parse(html)

    history = document.sections[0]

    assert history.title == "History"
    assert len(history.children) == 1
    assert history.children[0].title == "Ancient history"
    assert history.children[0].level == 4


def test_parse_document_without_headings(parser):
    html = """
    <p>First paragraph.</p>
    <p>Second paragraph.</p>
    """

    document = parser.parse(html)

    assert document.sections == ()
    assert "First paragraph." in document.text
    assert "Second paragraph." in document.text


def test_parse_nested_section_hierarchy(parser):
    html = """
    <h2>History</h2>
    <p>General history.</p>

    <h3>Ancient history</h3>
    <p>Ancient events.</p>

    <h4>First era</h4>
    <p>First era events.</p>
    """

    document = parser.parse(html)

    history = document.sections[0]
    ancient = history.children[0]
    first_era = ancient.children[0]

    assert history.title == "History"
    assert ancient.title == "Ancient history"
    assert first_era.title == "First era"
    assert first_era.level == 4
    assert first_era.text == "First era events."


def test_parse_internal_and_external_links(parser):
    html = """
    <a href="/wiki/Stormwind_City">Stormwind</a>
    <a href="https://example.com">External website</a>
    """

    document = parser.parse(html)

    assert len(document.links) == 2

    assert document.links[0].url == "/wiki/Stormwind_City"
    assert document.links[0].text == "Stormwind"

    assert document.links[1].url == "https://example.com"
    assert document.links[1].text == "External website"


def test_parse_link_without_text(parser):
    html = '<a href="/wiki/Warcraft"></a>'

    document = parser.parse(html)

    assert len(document.links) == 1
    assert document.links[0].url == "/wiki/Warcraft"
    assert document.links[0].text is None


def test_parse_ignores_links_without_href(parser):
    html = """
    <a>Link without destination</a>
    <a href="">Empty destination</a>
    <a href="/wiki/Warcraft">Valid link</a>
    """

    document = parser.parse(html)

    assert len(document.links) == 1
    assert document.links[0].url == "/wiki/Warcraft"


def test_parse_images(parser):
    html = """
    <img
        src="/images/arthas.jpg"
        alt="Arthas Menethil"
        title="Arthas"
    >
    <img src="/images/frostmourne.jpg" alt="Frostmourne">
    """

    document = parser.parse(html)

    assert len(document.images) == 2

    assert document.images[0].src == "/images/arthas.jpg"
    assert document.images[0].alt == "Arthas Menethil"
    assert document.images[0].title == "Arthas"

    assert document.images[1].src == "/images/frostmourne.jpg"
    assert document.images[1].alt == "Frostmourne"
    assert document.images[1].title is None


def test_parse_image_without_optional_attributes(parser):
    html = '<img src="/images/warcraft.jpg">'

    document = parser.parse(html)

    assert len(document.images) == 1
    assert document.images[0].src == "/images/warcraft.jpg"
    assert document.images[0].alt is None
    assert document.images[0].title is None


def test_parse_ignores_images_without_src(parser):
    html = """
    <img alt="Missing source">
    <img src="">
    <img src="/images/valid.jpg">
    """

    document = parser.parse(html)

    assert len(document.images) == 1
    assert document.images[0].src == "/images/valid.jpg"


def test_parse_unordered_list(parser):
    html = """
    <ul>
        <li>Humans</li>
        <li>Orcs</li>
        <li>Elves</li>
    </ul>
    """

    document = parser.parse(html)

    assert len(document.lists) == 1

    result = document.lists[0]

    assert result.ordered is False
    assert len(result.items) == 3
    assert result.items[0].text == "Humans"
    assert result.items[1].text == "Orcs"
    assert result.items[2].text == "Elves"


def test_parse_ordered_list(parser):
    html = """
    <ol>
        <li>First era</li>
        <li>Second era</li>
        <li>Third era</li>
    </ol>
    """

    document = parser.parse(html)

    result = document.lists[0]

    assert result.ordered is True
    assert len(result.items) == 3
    assert result.items[0].text == "First era"
    assert result.items[2].text == "Third era"


def test_parse_nested_lists(parser):
    html = """
    <ul>
        <li>Alliance
            <ul>
                <li>Humans</li>
                <li>Dwarves</li>
            </ul>
        </li>
        <li>Horde
            <ul>
                <li>Orcs</li>
                <li>Trolls</li>
            </ul>
        </li>
    </ul>
    """

    document = parser.parse(html)

    assert len(document.lists) == 1

    alliance = document.lists[0].items[0]
    horde = document.lists[0].items[1]

    assert alliance.text == "Alliance"
    assert horde.text == "Horde"

    assert len(alliance.children) == 1
    assert len(horde.children) == 1

    assert alliance.children[0].items[0].text == "Humans"
    assert alliance.children[0].items[1].text == "Dwarves"

    assert horde.children[0].items[0].text == "Orcs"
    assert horde.children[0].items[1].text == "Trolls"

    # Nested lists must not appear as independent document lists.
    assert len(document.lists) == 1


def test_parse_mixed_nested_list_types(parser):
    html = """
    <ol>
        <li>First chapter
            <ul>
                <li>Introduction</li>
                <li>Development</li>
            </ul>
        </li>
        <li>Second chapter</li>
    </ol>
    """

    document = parser.parse(html)

    result = document.lists[0]

    assert result.ordered is True
    assert result.items[0].text == "First chapter"
    assert result.items[0].children[0].ordered is False
    assert result.items[0].children[0].items[0].text == "Introduction"

def test_parse_multiple_independent_lists(parser):
    html = """
    <ul>
        <li>Alliance</li>
    </ul>

    <ol>
        <li>First event</li>
    </ol>
    """

    document = parser.parse(html)

    assert len(document.lists) == 2
    assert document.lists[0].ordered is False
    assert document.lists[1].ordered is True

def test_parse_list_with_nested_inline_elements(parser):
    html = """
    <ul>
        <li><strong>Arthas</strong> Menethil</li>
        <li><em>Jaina</em> Proudmoore</li>
    </ul>
    """

    document = parser.parse(html)

    result = document.lists[0]

    assert result.items[0].text == "Arthas Menethil"
    assert result.items[1].text == "Jaina Proudmoore"


def test_parse_table_with_headers_and_rows(parser):
    html = """
    <table>
        <thead>
            <tr>
                <th>Name</th>
                <th>Race</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td>Arthas</td>
                <td>Human</td>
            </tr>
            <tr>
                <td>Thrall</td>
                <td>Orc</td>
            </tr>
        </tbody>
    </table>
    """

    document = parser.parse(html)

    assert len(document.tables) == 1

    table = document.tables[0]

    assert len(table.rows) == 3

    assert table.rows[0].cells[0].text == "Name"
    assert table.rows[0].cells[0].is_header is True
    assert table.rows[0].cells[1].text == "Race"

    assert table.rows[1].cells[0].text == "Arthas"
    assert table.rows[1].cells[1].text == "Human"

    assert table.rows[2].cells[0].text == "Thrall"
    assert table.rows[2].cells[1].text == "Orc"


def test_parse_table_without_headers(parser):
    html = """
    <table>
        <tr>
            <td>Stormwind</td>
            <td>Eastern Kingdoms</td>
        </tr>
    </table>
    """

    document = parser.parse(html)

    table = document.tables[0]

    assert len(table.rows) == 1
    assert table.rows[0].cells[0].text == "Stormwind"
    assert table.rows[0].cells[0].is_header is False


def test_parse_table_cell_spans(parser):
    html = """
    <table>
        <tr>
            <th colspan="2">Alliance</th>
        </tr>
        <tr>
            <td rowspan="2">Humans</td>
            <td>Stormwind</td>
        </tr>
        <tr>
            <td>Lordae ron</td>
        </tr>
    </table>
    """

    document = parser.parse(html)

    table = document.tables[0]

    alliance = table.rows[0].cells[0]
    humans = table.rows[1].cells[0]

    assert alliance.text == "Alliance"
    assert alliance.colspan == 2
    assert alliance.is_header is True

    assert humans.text == "Humans"
    assert humans.rowspan == 2


def test_parse_table_invalid_span_values(parser):
    html = """
    <table>
        <tr>
            <td colspan="invalid" rowspan="-1">Invalid</td>
            <td colspan="0" rowspan="0">Zero</td>
        </tr>
    </table>
    """

    document = parser.parse(html)

    cells = document.tables[0].rows[0].cells

    assert cells[0].colspan == 1
    assert cells[0].rowspan == 1

    assert cells[1].colspan == 1
    assert cells[1].rowspan == 0


def test_parse_multiple_tables(parser):
    html = """
    <table>
        <tr><td>First table</td></tr>
    </table>

    <table>
        <tr><td>Second table</td></tr>
    </table>
    """

    document = parser.parse(html)

    assert len(document.tables) == 2
    assert document.tables[0].rows[0].cells[0].text == "First table"
    assert document.tables[1].rows[0].cells[0].text == "Second table"


def test_parse_nested_table(parser):
    html = """
    <table>
        <tr>
            <td>
                Outer content
                <table>
                    <tr>
                        <td>Nested value</td>
                    </tr>
                </table>
            </td>
        </tr>
    </table>
    """

    document = parser.parse(html)

    assert len(document.tables) == 1

    cell = document.tables[0].rows[0].cells[0]

    assert "Outer content" in cell.text
    assert "Nested value" in cell.text

def test_parse_preserves_paragraph_boundaries(parser):
    html = """
    <p>First paragraph.</p>
    <p>Second paragraph.</p>
    <p>Third paragraph.</p>
    """

    document = parser.parse(html)

    assert document.text == (
        "First paragraph.\n\n"
        "Second paragraph.\n\n"
        "Third paragraph."
    )


def test_parse_preserves_inline_text_without_artificial_spaces(parser):
    html = """
    <p><strong>Arthas</strong> Menethil</p>
    <p><em>Jaina</em> Proudmoore</p>
    """

    document = parser.parse(html)

    assert document.text == (
        "Arthas Menethil\n\n"
        "Jaina Proudmoore"
    )


def test_parse_preserves_line_breaks(parser):
    html = "<p>First line.<br>Second line.</p>"

    document = parser.parse(html)

    assert document.text == "First line.\nSecond line."


def test_parse_preserves_paragraph_boundaries_inside_sections(parser):
    html = """
    <h2>History</h2>
    <p>First historical event.</p>
    <p>Second historical event.</p>
    """

    document = parser.parse(html)

    assert document.sections[0].text == (
        "First historical event.\n\n"
        "Second historical event."
    )