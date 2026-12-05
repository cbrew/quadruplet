package com.cbrew.golden

import com.cbrew.chart.Chart
import com.cbrew.chart.FeatureGrammar
import com.cbrew.fstruct.notation.IntegratedParser
import com.cbrew.logic.drtThreads
import com.cbrew.logic.resolveAnaphora
import com.cbrew.logic.retrieve
import com.cbrew.unify.FeatureMap
import com.cbrew.unify.Grammar
import com.cbrew.unify.pretty
import java.io.File
import kotlin.test.Test

/**
 * Writes the readings of storage.fcfg, drt.fcfg and drt-storage.fcfg for
 * tools/nltk/compare.py, which compares them with NLTK's. Does nothing
 * unless run with -Dnltk.dir=<dir>:
 *
 *   mvn test -Dtest=NltkDumpTest -Dnltk.dir=DIR
 *
 * Reads DIR/storage.in (a sentence per line) and DIR/drt.in (a discourse
 * per line, each sentence ended by " ."), and writes DIR/storage.kotlin
 * and DIR/drt.kotlin, tab-separated:
 *
 *   storage.kotlin: sentence, number of the solution, reading; the
 *       readings of a solution in the order retrieve gives them
 *   drt.kotlin: grammar, discourse, thread, the thread with its pronouns
 *       resolved or FAIL
 *
 * A sentence or discourse with no solution gets one line saying NOPARSE.
 */
class NltkDumpTest {

    private fun grammar(file: String) = FeatureGrammar(
            IntegratedParser.toGrammar(File("src/test/resources/$file").readText()) as Grammar)

    private fun solutions(g: FeatureGrammar, words: String, cat: String): List<FeatureMap> {
        val chart = Chart(words.split(" ").toTypedArray())
        chart.parse(g)
        return chart.solutions().map { it.category as FeatureMap }.filter { it["cat"].toString() == cat }
    }

    @Test
    fun dump() {
        val dir = File(System.getProperty("nltk.dir") ?: return)

        File(dir, "storage.kotlin").printWriter().use { out ->
            val g = grammar("storage.fcfg")
            for (sentence in File(dir, "storage.in").readLines()) {
                val sols = solutions(g, sentence, "S")
                if (sols.isEmpty()) out.println("$sentence\t-1\tNOPARSE")
                sols.forEachIndexed { i, s ->
                    for (r in retrieve(s)) out.println("$sentence\t$i\t${r.pretty()}")
                }
            }
        }

        File(dir, "drt.kotlin").printWriter().use { out ->
            for (file in listOf("drt.fcfg", "drt-storage.fcfg")) {
                val g = grammar(file)
                for (discourse in File(dir, "drt.in").readLines()) {
                    val threads = solutions(g, discourse, "D").flatMap { drtThreads(it) }
                    if (threads.isEmpty()) out.println("$file\t$discourse\tNOPARSE\t")
                    for (t in threads)
                        out.println("$file\t$discourse\t${t.pretty()}\t${resolveAnaphora(t)?.pretty() ?: "FAIL"}")
                }
            }
        }
    }
}
