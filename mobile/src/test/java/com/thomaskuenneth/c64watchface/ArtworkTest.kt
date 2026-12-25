package com.thomaskuenneth.c64watchface

import java.io.File
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assume.assumeTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class ArtworkTest {

    @get:Rule
    val output = TemporaryFolder()

    @Test
    fun theIconScript_writesTheCommittedFiles_byteForByte() {
        assertWriteTheCommittedFiles(
            listOf("render_launcher_icon.py"),
            listOf(
                "artwork/ic_launcher.svg",
                "mobile/src/main/res/mipmap-anydpi-v26/ic_launcher.xml",
                "mobile/src/main/res/mipmap-anydpi/ic_launcher.xml",
                "mobile/src/main/res/drawable/ic_launcher_foreground.xml",
                "mobile/src/main/res/drawable/ic_launcher_monochrome.xml",
                "fastlane/metadata/android/en-US/images/icon.png",
            ),
        )
    }

    @Test
    fun theGraphicsScript_writesTheCommittedFiles_byteForByte() {
        assertWriteTheCommittedFiles(
            listOf("render_graphics.py"),
            listOf(
                "fastlane/metadata/android/en-US/images/featureGraphic.png",
                "artwork/GitHub social media preview.png",
            ),
        )
    }

    private fun assertWriteTheCommittedFiles(scripts: List<String>, files: List<String>) {
        listOf(PYTHON, "rsvg-convert", "magick").forEach { assumeTrue("$it is not available", isAvailable(it)) }

        scripts.forEach { script ->
            val process = ProcessBuilder(PYTHON, "-I", File("../artwork/$script").path, output.root.path)
                .redirectErrorStream(true).start()
            val log = process.inputStream.bufferedReader().readText()
            assertEquals("$script failed: $log", 0, process.waitFor())
        }

        val written = output.root.walkTopDown().filter { it.isFile }.map { it.relativeTo(output.root).invariantSeparatorsPath }
        assertEquals("$scripts write other files", files.toSet(), written.toSet())
        files.forEach { file ->
            assertArrayEquals("$file differs from what $scripts write", File(output.root, file).readBytes(), File("../$file").readBytes())
        }
    }

    private fun isAvailable(tool: String) =
        runCatching { ProcessBuilder(tool, "--version").start().waitFor() == 0 }.getOrDefault(false)

    private companion object {
        const val PYTHON = "python3"
    }
}
