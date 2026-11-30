package com.thomaskuenneth.c64watchface

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.w3c.dom.Element
import org.w3c.dom.Node
import java.io.File
import javax.imageio.ImageIO
import javax.xml.parsers.DocumentBuilderFactory

private val SCENES = listOf(
    File("../watchface/src/main/res/raw/watchface_round.xml"),
    File("../watchface/src/main/res/raw/watchface_square.xml"),
)

private val LOCALES = listOf("values", "values-de")

private const val CANVAS = 450
private const val DAY_OF_MONTH_CELLS = 3
private val LEAF_NAME = Regex("""(day|night)_(24h|12h)_(secs|nosecs)_(yes|no)""")

private fun language(locale: String) = locale.removePrefix("values").removePrefix("-")

private fun scene(file: File): Element =
    DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(file).documentElement

private fun elements(root: Element, tag: String): List<Element> {
    val nodes = root.getElementsByTagName(tag)
    return (0 until nodes.length).map { index -> nodes.item(index) as Element }
}

private fun stringsIn(locale: String): Map<String, String> {
    val file = File("../watchface/src/main/res/$locale/strings.xml")
    return elements(scene(file), "string")
        .associate { string -> string.getAttribute("name") to string.textContent }
}

private fun attributeValues(root: Element, attribute: String): List<String> {
    val found = mutableListOf<String>()
    fun walk(node: Node) {
        if (node is Element) {
            node.getAttribute(attribute).takeIf { it.isNotEmpty() }?.let(found::add)
            (0 until node.childNodes.length).forEach { index -> walk(node.childNodes.item(index)) }
        }
    }
    walk(root)
    return found
}

class WatchFaceSceneTest {

    @Test
    fun everySceneIsWellFormedXml() {
        SCENES.forEach { file ->
            assertTrue("${file.name} is missing", file.isFile)
            assertEquals("WatchFace", scene(file).tagName)
        }
    }

    @Test
    fun everyStringReferenceResolvesInEveryLocale() {
        val declared = LOCALES.associateWith(::stringsIn)
        SCENES.forEach { file ->
            val root = scene(file)
            val referenced = (attributeValues(root, "displayName") +
                attributeValues(root, "screenReaderText") +
                attributeValues(root, "expression"))
                .filter { it.startsWith("@string/") }
                .map { it.removePrefix("@string/") }
            assertTrue("${file.name} references no strings", referenced.isNotEmpty())
            declared.forEach { (locale, names) ->
                referenced.forEach { name ->
                    assertTrue("$name missing in $locale (${file.name})", name in names.keys)
                }
            }
        }
    }

    @Test
    fun theDateUsesOurOwnWeekdayNamesInEveryLocale() {
        LOCALES.forEach { locale ->
            val strings = stringsIn(locale)
            (1..7).map { "weekday_$it" }.forEach { name ->
                val text = strings[name]
                assertTrue("$name missing in $locale", text != null)
                assertTrue("$name must not end with a dot in $locale", !text!!.endsWith("."))
            }
        }
    }

    @Test
    fun everyDateSiteOffersAllSevenWeekdays() {
        SCENES.forEach { file ->
            val sites = dateSites(scene(file))
            assertTrue("${file.name} has no date sites", sites.isNotEmpty())
            sites.forEach { site ->
                assertEquals(
                    "a date site in ${file.name} is missing weekdays",
                    (1..7).map { "weekday_$it" },
                    site.map { part -> part.weekday },
                )
            }
        }
    }

    @Test
    fun theSevenBranchesOfADateSiteAreIdenticalApartFromTheWeekday() {
        SCENES.forEach { file ->
            dateSites(scene(file)).forEach { site ->
                val shapes = site.map { part -> part.shape }.toSet()
                assertEquals("branches of a date site differ in ${file.name}: $shapes", 1, shapes.size)
            }
        }
    }

    @Test
    fun dateTextOfTheSameSizeIsLaidOutTheSameEverywhere() {
        SCENES.forEach { file ->
            val bySize = dateSites(scene(file)).flatten().groupBy { part -> part.size }
            assertTrue("${file.name} has no date text", bySize.isNotEmpty())
            bySize.forEach { (size, parts) ->
                assertEquals(
                    "date text at size $size is boxed differently in ${file.name}: " +
                        parts.map { part -> part.box }.toSet(),
                    1,
                    parts.map { part -> part.box }.toSet().size,
                )
            }
        }
    }

    @Test
    fun everyLeafCentresItsWidestRowInEveryLocaleItShips() {
        val dateCells = LOCALES.associate { locale ->
            val names = stringsIn(locale).filterKeys { it.startsWith("weekday_") }.values
            assertTrue("$locale has no weekday names", names.isNotEmpty())
            language(locale) to names.maxOf { it.length } + DAY_OF_MONTH_CELLS
        }
        SCENES.forEach { file ->
            val leaves = leaves(scene(file))
            assertEquals("${file.name} leaves", 16, leaves.size)
            leaves.forEach { leaf ->
                dateCells.forEach { (language, cells) ->
                    val widest = maxOf(leaf.timeCells, if (leaf.showsDate) cells else 0)
                    assertEquals(
                        "${leaf.name} is not centred for '$language' in ${file.name}" +
                            " (widest row $widest cells of ${leaf.size})",
                        (CANVAS - widest * leaf.size) / 2,
                        leaf.x + leaf.shiftFor(language),
                    )
                }
            }
        }
    }

    @Test
    fun everyDateBoxHoldsTheLongestWeekdayOfEveryLocale() {
        val cells = LOCALES.maxOf { locale ->
            stringsIn(locale).filterKeys { it.startsWith("weekday_") }.values.maxOf { it.length }
        } + DAY_OF_MONTH_CELLS
        SCENES.forEach { file ->
            val parts = dateSites(scene(file)).flatten()
            assertTrue("${file.name} has no date text", parts.isNotEmpty())
            parts.forEach { part ->
                val size = part.size.toInt()
                assertEquals(
                    "a date box in ${file.name} does not hold $cells cells of $size",
                    cells * size,
                    part.box.split(" ")[2].toInt(),
                )
            }
        }
    }

    @Test
    fun everyLocaleItShipsHasASquarePreviewOfTheSameSize() {
        val sizes = LOCALES.map { locale ->
            val language = language(locale)
            val folder = if (language.isEmpty()) "drawable" else "drawable-$language"
            val file = File("../watchface/src/main/res/$folder/preview.png")
            assertTrue("${file.path} is missing", file.isFile)
            val preview = ImageIO.read(file)
            assertEquals("${file.path} is not square", preview.width, preview.height)
            preview.width
        }
        assertEquals("the previews differ in size: $sizes", 1, sizes.toSet().size)
    }

    @Test
    fun everyConfigurationDefaultsToOneOfItsOptions() {
        SCENES.forEach { file ->
            val configurations = elements(scene(file), "ListConfiguration")
                .filter { it.hasAttribute("defaultValue") }
            assertEquals("${file.name} configurations", 3, configurations.size)
            configurations.forEach { configuration ->
                val options = elements(configuration, "ListOption").map { it.getAttribute("id") }
                assertTrue(
                    "${configuration.getAttribute("id")} default is not an option (${file.name})",
                    configuration.getAttribute("defaultValue") in options,
                )
            }
        }
    }

    private inner class Leaf(private val group: Element) {
        val name: String get() = group.getAttribute("name")
        private val clock: Element get() = elements(group, "DigitalClock").first()
        val size: Int get() = elements(clock, "Font").first().getAttribute("size").toInt()
        val x: Int get() = clock.getAttribute("x").toInt()
        val showsDate: Boolean
            get() = elements(group, "Expression")
                .any { it.textContent.contains("[DAY_OF_WEEK] == 1") }
        val timeCells: Int
            get() {
                val marker = elements(group, "Parameter")
                    .any { it.getAttribute("expression") == "[AMPM_STRING]" }
                return clock.getAttribute("width").toInt() / size + if (marker) 3 else 0
            }

        fun shiftFor(language: String): Int {
            val value = children(group, "Transform")
                .firstOrNull { it.getAttribute("target") == "x" }
                ?.getAttribute("value")
                ?: return 0
            val fallback = value.substringAfterLast(":")
            if (language.isEmpty()) return fallback.trim().toInt()
            val branch = Regex("""==\s*"$language"\s*\?\s*(-?\d+)""").find(value)
            return (branch?.groupValues?.get(1) ?: fallback).trim().toInt()
        }
    }

    private fun leaves(root: Element): List<Leaf> =
        elements(root, "Group")
            .filter { group -> LEAF_NAME.matches(group.getAttribute("name")) }
            .map(::Leaf)

    private data class DatePart(
        val weekday: String,
        val size: String,
        val box: String,
        val style: String,
    ) {
        val shape: String get() = "$size $box $style"
    }

    private fun datePart(part: Element): DatePart? {
        val weekday = elements(part, "Parameter")
            .map { it.getAttribute("expression") }
            .firstOrNull { it.startsWith("weekday_") }
            ?: return null
        val font = elements(part, "Font").first()
        val text = elements(part, "Text").first()
        return DatePart(
            weekday = weekday,
            size = font.getAttribute("size"),
            box = listOf(
                part.getAttribute("x"), part.getAttribute("y"),
                part.getAttribute("width"), part.getAttribute("height"),
                text.getAttribute("align"),
            ).joinToString(" "),
            style = listOf(
                font.getAttribute("color"), font.getAttribute("family"),
                elements(part, "Upper").isNotEmpty().toString(),
            ).joinToString(" "),
        )
    }

    private fun children(element: Element, tag: String): List<Element> =
        (0 until element.childNodes.length)
            .mapNotNull { index -> element.childNodes.item(index) as? Element }
            .filter { child -> child.tagName == tag }

    private fun ownExpressions(condition: Element): List<String> =
        children(condition, "Expressions")
            .flatMap { expressions -> children(expressions, "Expression") }
            .map { expression -> expression.textContent }

    private fun dateSites(root: Element): List<List<DatePart>> =
        elements(root, "Condition")
            .filter { condition ->
                ownExpressions(condition).any { it.contains("[DAY_OF_WEEK] == 1") }
            }
            .map { condition -> elements(condition, "PartText").mapNotNull(::datePart) }
            .filter { parts -> parts.isNotEmpty() }
}
