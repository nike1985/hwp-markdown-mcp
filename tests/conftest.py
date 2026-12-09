from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import pytest

HWPML = "http://www.hancom.co.kr/hwpml/2011"
OPF = "http://www.idpf.org/2007/opf/"
XML_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
NAMESPACES = {
    "ha": f"{HWPML}/app", "hp": f"{HWPML}/paragraph", "hs": f"{HWPML}/section",
    "hh": f"{HWPML}/head", "hc": f"{HWPML}/core", "hhs": f"{HWPML}/history",
    "hm": f"{HWPML}/master-page", "hpf": "http://www.hancom.co.kr/schema/2011/hpf",
    "dc": "http://purl.org/dc/elements/1.1/", "opf": OPF,
    "hp10": "http://www.hancom.co.kr/hwpml/2016/paragraph",
    "ooxmlchart": "http://www.hancom.co.kr/hwpml/2016/ooxmlchart",
    "hwpunitchar": "http://www.hancom.co.kr/hwpml/2016/HwpUnitChar",
    "epub": "http://www.idpf.org/2007/ops", "config": "urn:oasis:names:tc:opendocument:xmlns:config:1.0",
}
NS_DECL = " ".join(f'xmlns:{name}="{uri}"' for name, uri in NAMESPACES.items())


def paragraph(content: str, prop: int = 0, style: int = 0) -> str:
    return (
        f'<hp:p id="0" paraPrIDRef="{prop}" styleIDRef="{style}" pageBreak="0" '
        f'columnBreak="0" merged="0"><hp:run charPrIDRef="0">{content}</hp:run></hp:p>'
    )


def table_cell(r: int, c: int, text: str) -> str:
    return (
        f'<hp:tc name="" header="{int(r == 0)}" hasMargin="0" protect="0" '
        'editable="0" dirty="0" borderFillIDRef="1">'
        '<hp:subList id="" textDirection="HORIZONTAL" lineWrap="BREAK" vertAlign="CENTER" '
        'linkListIDRef="0" linkListNextIDRef="0" textWidth="0" textHeight="0" '
        'hasTextRef="0" hasNumRef="0">'
        f'{paragraph(f"<hp:t>{text}</hp:t>")}</hp:subList>'
        f'<hp:cellAddr colAddr="{c}" rowAddr="{r}"/><hp:cellSpan colSpan="1" rowSpan="1"/>'
        '<hp:cellSz width="10000" height="2000"/>'
        '<hp:cellMargin left="0" right="0" top="0" bottom="0"/></hp:tc>'
    )


def header_xml() -> str:
    langs = ("hangul", "latin", "hanja", "japanese", "other", "symbol", "user")
    fonts = "".join(
        f'<hh:fontface lang="{lang.upper()}" fontCnt="1">'
        '<hh:font id="0" face="Noto Sans" type="TTF"/></hh:fontface>'
        for lang in langs
    )
    character_shapes = []
    for prop, value in [("fontRef", 0), ("ratio", 100), ("spacing", 0), ("relSz", 100), ("offset", 0)]:
        attrs = " ".join(f'{lang}="{value}"' for lang in langs)
        character_shapes.append(f"<hh:{prop} {attrs}/>")
    margins = "".join(f'<hc:{edge} value="0" unit="HWPUNIT"/>' for edge in ("intent", "left", "right", "prev", "next"))
    spacing = f'<hh:margin>{margins}</hh:margin><hh:lineSpacing type="PERCENT" value="160" unit="HWPUNIT"/>'
    headings = "".join(
        f'<hh:paraPr id="{i}" tabPrIDRef="0"><hh:align horizontal="LEFT" vertical="BASELINE"/>'
        f'<hh:heading type="{kind}" idRef="{int(i != 0)}" level="0"/>'
        '<hh:breakSetting breakLatinWord="KEEP_WORD" breakNonLatinWord="BREAK_WORD" '
        'widowOrphan="0" keepWithNext="0" keepLines="0" pageBreakBefore="0" lineWrap="BREAK"/>'
        '<hh:autoSpacing eAsianEng="0" eAsianNum="0"/>'
        f'<hp:switch><hp:case hp:required-namespace="{NAMESPACES["hwpunitchar"]}">{spacing}</hp:case>'
        f'<hp:default>{spacing}</hp:default></hp:switch><hh:border borderFillIDRef="1"/></hh:paraPr>'
        for i, kind in enumerate(("NONE", "OUTLINE", "BULLET", "NUMBER"))
    )
    return f"""{XML_DECL}<hh:head {NS_DECL} version="1.5" secCnt="1">
      <hh:beginNum page="1" footnote="1" endnote="1" pic="1" tbl="1" equation="1"/>
      <hh:refList>
        <hh:fontfaces itemCnt="7">{fonts}</hh:fontfaces>
        <hh:borderFills itemCnt="1"><hh:borderFill id="1"/></hh:borderFills>
        <hh:charProperties itemCnt="1"><hh:charPr id="0" height="1000">
          {"".join(character_shapes)}</hh:charPr></hh:charProperties>
        <hh:tabProperties itemCnt="1"><hh:tabPr id="0" autoTabLeft="0" autoTabRight="0"/></hh:tabProperties>
        <hh:numberings itemCnt="1"><hh:numbering id="1" start="1">
          <hh:paraHead level="1" numFormat="DIGIT" start="1">^1.</hh:paraHead>
        </hh:numbering></hh:numberings>
        <hh:bullets itemCnt="1"><hh:bullet id="1" char="•" useImage="0"><hh:paraHead level="1"/></hh:bullet></hh:bullets>
        <hh:paraProperties itemCnt="4">{headings}</hh:paraProperties>
        <hh:styles itemCnt="2">
          <hh:style id="0" type="PARA" name="바탕글" engName="Normal" paraPrIDRef="0" charPrIDRef="0" nextStyleIDRef="0" langID="1042" lockForm="0"/>
          <hh:style id="1" type="PARA" name="개요 1" engName="Outline 1" paraPrIDRef="1" charPrIDRef="0" nextStyleIDRef="0" langID="1042" lockForm="0"/>
        </hh:styles>
      </hh:refList>
      <hh:compatibleDocument targetProgram="HWP201X"><hh:layoutCompatibility/></hh:compatibleDocument>
      <hh:trackchangeConfig flags="0"/>
    </hh:head>"""


@pytest.fixture
def sample_hwpx(tmp_path: Path) -> Path:
    """Write a new HWPX package for every test, including its styles and OPF spine."""
    path = tmp_path / "분기 보고서.hwpx"
    rows = [("항목", "금액", "비고"), ("자료 | 원본", "120", "첫 줄<hp:lineBreak/>둘째 줄")]
    table = (
        '<hp:tbl id="1" zOrder="0" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" '
        'lock="0" dropcapstyle="None" pageBreak="CELL" repeatHeader="1" rowCnt="2" colCnt="3" '
        'cellSpacing="0" borderFillIDRef="1" noAdjust="0">'
        '<hp:sz width="30000" widthRelTo="ABSOLUTE" height="4000" heightRelTo="ABSOLUTE" protect="0"/>'
        '<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" '
        'holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="PARA" vertAlign="TOP" '
        'horzAlign="LEFT" vertOffset="0" horzOffset="0"/>'
        '<hp:outMargin left="0" right="0" top="0" bottom="0"/>'
        '<hp:inMargin left="0" right="0" top="0" bottom="0"/>'
    )
    for r, row in enumerate(rows):
        cells = "".join(table_cell(r, c, text) for c, text in enumerate(row))
        table += f"<hp:tr>{cells}</hp:tr>"
    body = "".join((
        paragraph('<hp:secPr id="0"><hp:startNum pageStartsOn="BOTH" page="0" pic="0" tbl="0" equation="0"/>'
                  '<hp:visibility hideFirstHeader="0" hideFirstFooter="0" hideFirstMasterPage="0" '
                  'border="SHOW_ALL" fill="SHOW_ALL" hideFirstPageNum="0" hideFirstEmptyLine="0"/>'
                  '<hp:pagePr width="59528" height="84186">'
                  '<hp:margin header="0" footer="0" gutter="0" left="4000" right="4000" top="4000" bottom="4000"/>'
                  '</hp:pagePr></hp:secPr><hp:ctrl><hp:colPr id="" type="NEWSPAPER" layout="LEFT" '
                  'colCount="1" sameSz="1" sameGap="0"/></hp:ctrl><hp:t>분기 보고서</hp:t>', prop=1, style=1),
        paragraph("<hp:t>정산 결과입니다.</hp:t>"),
        paragraph("<hp:t>자료 수집</hp:t>", prop=2),
        paragraph("<hp:t>금액 검토</hp:t>", prop=3),
        paragraph(table + "</hp:tbl>"),
    ))
    section = f'{XML_DECL}<hs:sec {NS_DECL}>{body}</hs:sec>'
    package = f"""<opf:package xmlns:opf="{OPF}" version="" unique-identifier="" id="">
      <opf:metadata><opf:title>분기 보고서</opf:title><opf:language>ko</opf:language>
        <opf:meta name="creator" content="text">김하늘</opf:meta></opf:metadata>
      <opf:manifest>
        <opf:item id="header" href="Contents/header.xml" media-type="application/xml"/>
        <opf:item id="section0" href="Contents/section0.xml" media-type="application/xml"/>
        <opf:item id="settings" href="settings.xml" media-type="application/xml"/>
      </opf:manifest>
      <opf:spine><opf:itemref idref="header" linear="yes"/><opf:itemref idref="section0" linear="yes"/></opf:spine>
    </opf:package>"""
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("mimetype", "application/hwp+zip", compress_type=ZIP_STORED)
        archive.writestr("version.xml", f'<hv:HCFVersion xmlns:hv="{HWPML}/version" '
                         'tagetApplication="WORDPROCESSOR" major="5" minor="1" '
                         'micro="1" buildNumber="0" os="1" xmlVersion="1.5" '
                         'application="hwp-markdown-mcp tests" appVersion="1"/>')
        archive.writestr("META-INF/container.xml", """
          <ocf:container xmlns:ocf="urn:oasis:names:tc:opendocument:xmlns:container"><ocf:rootfiles>
            <ocf:rootfile full-path="Contents/content.hpf" media-type="application/hwpml-package+xml"/>
          </ocf:rootfiles></ocf:container>""")
        archive.writestr("META-INF/manifest.xml", '<odf:manifest xmlns:odf="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"/>')
        archive.writestr("settings.xml", f'<ha:HWPApplicationSetting xmlns:ha="{HWPML}/app"/>')
        archive.writestr("Contents/content.hpf", package)
        archive.writestr("Preview/PrvText.txt", "분기 보고서")
        archive.writestr("Contents/header.xml", header_xml())
        archive.writestr("Contents/section0.xml", section)
    return path
