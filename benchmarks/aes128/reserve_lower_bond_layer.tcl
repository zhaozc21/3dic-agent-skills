# Keep lower M10 available for F2F via landings. Route the pad accesses on M9.
set p $::env(AES_TIER_PLATFORM)
set prepared $::env(AES_PREP_DIR)
read_lef $p/lef/NangateOpenCellLibrary.tech21.lef
read_lef $p/lef_bottom/NangateOpenCellLibrary.macro.mod.bottom.lef
read_def $prepared/bottom.def
set layer [[ord::get_db_tech] findLayer M9]
set changed 0
foreach term [[ord::get_db_block] getBTerms] {
    if {![regexp {^HBT_[0-9]+$} [$term getName]]} {continue}
    set pins [$term getBPins]
    if {[llength $pins] != 1} {error "Expected one virtual bonding pin for [$term getName]"}
    set pin [lindex $pins 0]
    set boxes [$pin getBoxes]
    if {[llength $boxes] != 1} {error "Expected one bonding-pad box for [$term getName]"}
    set box [lindex $boxes 0]
    if {[[$box getTechLayer] getName] ne "M10"} {error "Unexpected original bonding layer"}
    set rectangle [list [$box xMin] [$box yMin] [$box xMax] [$box yMax]]
    odb::dbBPin_destroy $pin
    set pin [odb::dbBPin_create $term]
    $pin setPlacementStatus FIRM
    odb::dbBox_create $pin $layer {*}$rectangle
    incr changed
}
if {!$changed} {error "No lower virtual bonding pads were prepared"}
puts "AES_LOWER_BOND_ACCESSES count=$changed"
write_def $prepared/bottom-escape.def
exit
