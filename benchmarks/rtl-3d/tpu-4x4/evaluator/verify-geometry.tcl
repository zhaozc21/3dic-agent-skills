# Native readback of the same routed DEF used for timing. A GCell grid is
# needed for the DRC engine's tiling even though the layout is already routed.
set output $::env(TIMING_OUT)
set files [open $::env(TIMING_LEFS) r]
while {[gets $files path] >= 0} {
    if {$path ne ""} {read_lef $path}
}
close $files
read_def $::env(TIMING_DEF)
set_thread_count $::env(TIMING_THREADS)
set block [ord::get_db_block]
set grid [$block getGCellGrid]
if {$grid eq "NULL"} {
    set grid [odb::dbGCellGrid_create $block]
}
$grid resetGrid
set die [$block getDieArea]
set step [expr {5 * [$block getDbUnitsPerMicron]}]
$grid addGridPatternX [$die xMin] [expr {2 + ([$die xMax] - [$die xMin]) / $step}] $step
$grid addGridPatternY [$die yMin] [expr {2 + ([$die yMax] - [$die yMin]) / $step}] $step
set_routing_layers -signal M1-M1_m
drt::check_drc -marker_name TPU_Final_DRC -output_file $output/detailed-route.drc
foreach group [$block getMarkerCategories] {
    if {[$group getName] eq "TPU_Final_DRC"} {
        puts "TPU_NATIVE_DRC [$group getMarkerCount]"
        exit
    }
}
error "The native DRC marker category is missing."
