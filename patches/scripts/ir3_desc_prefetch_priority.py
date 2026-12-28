#!/usr/bin/env python3
"""
Unconditional-First Descriptor Prefetching for Adreno 730 (ir3_nir_opt_preamble.c).

On Adreno 7xx gen1 (A725/A730) shaders have a small hardware descriptor
prefetch budget (max_desc_prefetches_fs = 4 tex/SSBO + 4 sampler/UBO slots).
Upstream ir3_nir_opt_prefetch_descriptors() walks NIR blocks in program order
and stops once the slots are full, so a descriptor used only inside an early
if-branch can take a slot from a descriptor that every invocation needs.

A descriptor prefetch only hides the latency of the first descriptor fetch of
a draw: once the descriptor is in the descriptor cache, all later waves and
loop iterations hit it anyway. The value of a prefetch therefore depends on
how likely the descriptor is to be used at all, not on how often it is used.

This pass keeps the upstream loop body untouched (including the MR !45752 and
MR !46556 early-preamble safety checks) and runs it in two passes:
  1. blocks without any enclosing if (executed by every invocation, including
     plain loop bodies), in program order;
  2. blocks inside if-branches, in program order (skipped entirely when the
     shader has no conditional blocks).
If all candidates fit into the budget the selected set equals upstream; only
the emission order inside the preamble differs. No allocation, no sorting.
100% bit-exact FP32, works identically on Wave64 (pinned-64) and Wave128.
"""
from pathlib import Path

ANCHOR_HELPER = """static bool
prefetch_index_is_immediate(nir_def *desc)"""

REPLACE_HELPER = """static bool
block_is_conditional(const nir_block *block)
{
   for (const nir_cf_node *node = block->cf_node.parent;
        node != NULL; node = node->parent) {
      if (node->type == nir_cf_node_if)
         return true;
   }
   return false;
}

static bool
prefetch_index_is_immediate(nir_def *desc)"""

LOOP_HEAD = """   nir_foreach_block (block, main) {
      nir_foreach_instr (instr, block) {
         nir_def *descs[2] = { NULL, NULL };
         nir_def *preamble_descs[2] = { NULL, NULL };
"""
LOOP_TAIL = "\nfinished:"


def patch_loop(text: str, label: str) -> str:
    c = text.count(LOOP_HEAD)
    if c != 1:
        raise SystemExit(f"ERROR: {label}: expected 1 loop head, found {c}")
    start = text.index(LOOP_HEAD)
    end = text.index(LOOP_TAIL, start)
    body = text[start:end]
    if not body.endswith("   }\n"):
        raise SystemExit(f"ERROR: {label}: unexpected loop tail")
    if "goto finished;" not in body or "keep_early_preamble" not in body:
        raise SystemExit(f"ERROR: {label}: upstream loop body changed")
    lines = body.split("\n")
    # Skip the block header; the conditional filter is inserted right after it.
    inner = ["   " + l if l else l for l in lines[1:]]
    new_body = "\n".join(
        [
            "   /* Pass 0: blocks executed by every invocation (incl. plain loop",
            "    * bodies); pass 1: blocks inside if-branches (skipped if none exist).",
            "    * A prefetch only hides the first descriptor fetch of a draw, so",
            "    * likelihood of use matters, not use count. Within a pass the",
            "    * upstream program order is kept.",
            "    */",
            "   bool has_conditional = false;",
            "   for (unsigned pass = 0; pass < 2; pass++) {",
            "      if (pass == 1 && !has_conditional)",
            "         break;",
            "      nir_foreach_block (block, main) {",
            "         bool cond = block_is_conditional(block);",
            "         if (pass == 0 && cond) {",
            "            has_conditional = true;",
            "            continue;",
            "         }",
            "         if (pass == 1 && !cond)",
            "            continue;",
            "",
        ]
        + inner
    )
    new_body = new_body.rstrip("\n") + "\n   }\n"
    return text[:start] + new_body + text[end:]


def main() -> None:
    p = Path("src/freedreno/ir3/ir3_nir_opt_preamble.c")
    text = p.read_text()
    c = text.count(ANCHOR_HELPER)
    if c != 1:
        raise SystemExit(f"ERROR: helper anchor in {p}: expected 1 match, found {c}")
    text = text.replace(ANCHOR_HELPER, REPLACE_HELPER, 1)
    print(f"Patched add block_is_conditional helper in {p}")
    text = patch_loop(text, str(p))
    print(f"Patched unconditional-first descriptor prefetch loop in {p}")
    p.write_text(text)


if __name__ == "__main__":
    main()
