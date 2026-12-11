# Runs the established OpenROAD/OpenSTA checkpoint analysis and reads the
# OpenDB wire connectivity created when OpenRCX orders the routed shapes.
source $::env(TPU_TIMING_SCRIPT)
set block [ord::get_db_block]
set report [open $::env(TIMING_OUT)/wire-status.tsv w]
set bonds [open $::env(TIMING_OUT)/bond-sites.tsv w]
puts $report "net\tpins\tordered\tdisconnected\tbottom\tupper\tbonds"
puts $bonds "net\tx_dbu\ty_dbu\tvia"
set decoder [odb::dbWireDecoder]
foreach net [$block getNets] {
    if {[$net isSpecial] || [$net getSigType] in {POWER GROUND}} {continue}
    set terminals [expr {[$net getBTermCount] + [llength [$net getITerms]]}]
    set tiers {}
    foreach port [$net getITerms] {
        set master [[[$port getInst] getMaster] getName]
        if {![regexp {_(bottom|upper)$} $master -> tier]} {error "Missing tier for $master"}
        dict set tiers $tier 1
    }
    foreach port [$net getBTerms] {
        foreach pin [$port getBPins] {
            foreach box [$pin getBoxes] {
                set layer [[$box getTechLayer] getName]
                dict set tiers [expr {[string match *_m $layer] ? "upper" : "bottom"}] 1
            }
        }
    }
    set name [$net getName]
    set sites {}
    set wire [$net getWire]
    if {$wire ne "NULL"} {
        $decoder begin $wire
        while {[set op [$decoder next]] != $odb::dbWireDecoder_END_DECODE} {
            if {$op == $odb::dbWireDecoder_TECH_VIA} {
                set via [$decoder getTechVia]
            } elseif {$op == $odb::dbWireDecoder_VIA} {
                set via [$decoder getVia]
            } else {
                continue
            }
            foreach box [$via getBoxes] {
                if {[[$box getTechLayer] getName] eq "hb_layer"} {
                    lassign [$decoder getPoint] x y
                    set point [list $x $y]
                    if {[dict exists $sites $point]} {error "Duplicate bond on $name at $point"}
                    dict set sites $point [$via getName]
                    puts $bonds "$name\t$x\t$y\t[$via getName]"
                    break
                }
            }
        }
    }
    puts $report [join [list $name $terminals [$net isWireOrdered] [$net isDisconnected] \
        [dict exists $tiers bottom] [dict exists $tiers upper] [dict size $sites]] "\t"]
}
close $bonds
close $report
puts "TPU_CONNECTIVITY_CAPTURED"
