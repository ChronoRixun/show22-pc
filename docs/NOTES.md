# Show 22 port notes

## 0.1.0 engine changes

The series starts with the 15 Show 20 patches and Show 21's graphics patch (0016). Show 22 uses its own title ID, CUSA29733.

- **0017** enables the shared graphics fixes for Show 22 and keeps its texture tables at 1,024 entries. It folds Show 22's ambient cube-probe compute reduction (`32dc22e7ebcbc521`, a 16×16×6 workgroup) to avoid device loss during the lineup intro.
- **0018** records constant-buffer reads before dead-code elimination so depth and colour shader permutations reserve the same flattened constant buffer descriptor. The depth version can drop every read during optimization, but its layout must still match the colour version. Show 22 uses a new shader-cache tag (`-flatbuf2`, or `-flatbuf2-dma` with direct memory access) so older cache entries are rebuilt.
- **0019** (shared with Show 20) names the running game, read from its own param.sfo, in the settings overlay title and the unsupported-CPU dialog. They previously said "MLB The Show 24". Checked: `bb-probe.exe --dialog-title --app0 <CUSA29733>` prints "MLB The Show 22".

Show 22 imports the pool expansion function, so it does not need Show 21's memory pool commit patch. Patch 0017 handles the Show 22 shader variant.

## Open cold-cache issue

A rare game-heap allocation failure was observed only when cold-cache runs were slowed, including a run that overlapped another game. A cold run without that overlap reached live pitches in the attract game on an RTX 5070. The cause and frequency on slower PCs remain unknown.
