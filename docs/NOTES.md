# Show 22 port notes

## 0.1.0 engine changes

The series starts with the 15 Show 20 patches and Show 21's graphics patch (0016). Show 22 uses its own title ID, CUSA29733.

- **0017** enables the shared graphics fixes for Show 22 and keeps its texture tables at 1,024 entries. It folds Show 22's ambient cube-probe compute reduction (`32dc22e7ebcbc521`, a 16×16×6 workgroup) to avoid device loss during the lineup intro.
- **0018** records constant-buffer reads before dead-code elimination so depth and colour shader permutations reserve the same flattened constant buffer descriptor. The depth version can drop every read during optimization, but its layout must still match the colour version. Show 22 uses a new shader-cache tag (`-flatbuf2`, or `-flatbuf2-dma` with direct memory access) so older cache entries are rebuilt.
- **0019** (shared with Show 20) names the running game, read from its own param.sfo, in the settings overlay title and the unsupported-CPU dialog. They previously said "MLB The Show 24". Checked: `bb-probe.exe --dialog-title --app0 <CUSA29733>` prints "MLB The Show 22".
- **0020** gives the game's PersistentDF heap 128 MiB more direct memory (688 to 816 MiB; 1,128 MiB with its 312 MiB flexible part). Without it the heap fragments until a 33.7 MB allocation at the starting-lineup load fails (the game logs `AF1 PF471EA1B R33685536 ...` and stops). That happened on every run on an Intel Core i7-14700F and on rare slowed runs on a Ryzen 5700X. It is on by default for CUSA29733 1.00; `BB_SHOW22_HEAP_128=0` restores the original size. The patch also adds the diagnostic `BB_CPU_PATCH=sse4a` mode (off by default).

Show 22 imports the pool expansion function, so it does not need Show 21's memory pool commit patch. Patch 0017 handles the Show 22 shader variant.

## Open cold-cache issue

The rare game-heap failure seen before patch 0020 did not recur in testing on either PC after it.
