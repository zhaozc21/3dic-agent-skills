# Reload the published physical files and extract assembly and power evidence.
# Input and report paths are supplied by the runner.
set output $::env(AES_AUDIT_DIR)
set platform $::env(AES_TIER_PLATFORM)
set result $::env(AES_FINAL_PREFIX)

read_liberty $platform/lib_bottom/NangateOpenCellLibrary_typical.bottom.lib
read_liberty $platform/lib_upper/NangateOpenCellLibrary_typical.upper.lib
read_lef $platform/lef/NangateOpenCellLibrary.tech21.lef
read_lef $platform/lef_bottom/NangateOpenCellLibrary.macro.mod.bottom.lef
read_lef $platform/lef_upper/NangateOpenCellLibrary.macro.mod.upper.lef
read_def "${result}.def"
source [file join [file dirname [info script]] power_pins.tcl]
aes_power_pins 0
read_sdc "${result}.sdc"
read_spef "${result}.spef"
set_propagated_clock [all_clocks]
set clocks [all_clocks]
if {[llength $clocks] != 1 || abs([get_property [lindex $clocks 0] period] - 0.87) > 1e-6} {
    error "Final timing view must contain the single 0.87 ns AES clock"
}
if {![check_setup -verbose > $output/constraints.rpt]} {
    error "Final timing view has missing clock or endpoint constraints"
}

set status [open $output/timing.tsv w]
puts $status "check\tvalue_ns"
foreach {label mode} {setup max hold min} {
    set slack [format %.9f [sta::worst_slack -$mode]]
    set tns [format %.9f [sta::total_negative_slack -$mode]]
    puts $status "${label}_wns\t$slack"
    puts $status "${label}_tns\t$tns"
}
close $status
report_checks -path_delay min_max -format full_clock_expanded -group_path_count 10 > $output/timing.rpt

set block [ord::get_db_block]
if {![design_is_routed -verbose]} {
    error "Final DEF contains unrouted signal nets"
}
set_routing_layers -signal M2-M1_m
drt::check_drc -marker_name AES_Final_DRC -output_file $output/reloaded.drc
set marker_count ""
foreach group [$block getMarkerCategories] {
    if {[$group getName] eq "AES_Final_DRC"} {
        set marker_count [$group getMarkerCount]
    }
}
if {$marker_count eq ""} {
    error "Final DRC did not produce a marker category"
}
puts "AES_FINAL_DRC count=$marker_count"
set die [$block getDieArea]
set bounds [open $output/die.tsv w]
puts $bounds "dbu_per_um\txmin\tymin\txmax\tymax"
puts $bounds [join [list [$block getDbUnitsPerMicron] [$die xMin] [$die yMin] [$die xMax] [$die yMax]] "\t"]
close $bounds

set placement [open $output/placement.tsv w]
puts $placement "instance\tmaster\torient\tstatus\txmin\tymin\txmax\tymax"
foreach inst [$block getInsts] {
    set bbox [$inst getBBox]
    puts $placement [join [list [$inst getName] [[$inst getMaster] getName] [$inst getOrient] [$inst getPlacementStatus] \
        [$bbox xMin] [$bbox yMin] [$bbox xMax] [$bbox yMax]] "\t"]
}
close $placement
set rows [open $output/rows.tsv w]
puts $rows "xmin\tymin\txmax\tymax\tstep\torient"
foreach row [$block getRows] {
    set bbox [$row getBBox]
    puts $rows [join [list [$bbox xMin] [$bbox yMin] [$bbox xMax] [$bbox yMax] \
        [$row getSpacing] [$row getOrient]] "\t"]
}
close $rows

proc get_net_tiers {net} {
    set tiers {}
    foreach iterm [$net getITerms] {
        set master [[[$iterm getInst] getMaster] getName]
        if {![regexp {_(bottom|upper)$} $master -> tier]} {
            error "Tier annotation is missing for master $master"
        }
        dict set tiers $tier 1
    }
    foreach term [$net getBTerms] {
        foreach pin [$term getBPins] {
            foreach box [$pin getBoxes] {
                set layer [[$box getTechLayer] getName]
                dict set tiers [expr {[string match *_m $layer] ? "upper" : "bottom"}] 1
            }
        }
    }
    return $tiers
}

proc get_hbt_sites {net decoder} {
    set wire [$net getWire]
    if {$wire eq "NULL"} {return {}}
    $decoder begin $wire
    set sites {}
    while {[set opcode [$decoder next]] != $odb::dbWireDecoder_END_DECODE} {
        if {$opcode == $odb::dbWireDecoder_TECH_VIA} {
            set via [$decoder getTechVia]
        } elseif {$opcode == $odb::dbWireDecoder_VIA} {
            set via [$decoder getVia]
        } else {
            continue
        }
        foreach box [$via getBoxes] {
            if {[[$box getTechLayer] getName] eq "hb_layer"} {
                lassign [$decoder getPoint] x y
                dict set sites [list $x $y] [$via getName]
                break
            }
        }
    }
    return $sites
}

set contact_log [open $output/hbt.tsv w]
set net_log [open $output/cross-tier.tsv w]
puts $contact_log "net\tx_dbu\ty_dbu\tvia"
puts $net_log "net\tbottom\tupper\tcontacts"
set decoder [odb::dbWireDecoder]
set owners {}
set cross_count 0
set missing 0
set duplicates 0
foreach net [$block getNets] {
    if {[$net isSpecial] || [$net getSigType] in {POWER GROUND}} {continue}
    set tiers [get_net_tiers $net]
    set bottom [dict exists $tiers bottom]
    set upper [dict exists $tiers upper]
    set sites [get_hbt_sites $net $decoder]
    set name [$net getName]
    if {$bottom && $upper} {
        incr cross_count
        if {[dict size $sites] == 0} {incr missing}
    }
    if {($bottom && $upper) || [dict size $sites] > 0} {
        puts $net_log "$name\t$bottom\t$upper\t[dict size $sites]"
    }
    dict for {site via} $sites {
        lassign $site x y
        if {[dict exists $owners $site]} {incr duplicates}
        dict set owners $site $name
        puts $contact_log "$name\t$x\t$y\t$via"
    }
}
close $contact_log
close $net_log
puts "AES_CONTACTS crossing_nets=$cross_count unique_sites=[dict size $owners] missing=$missing duplicates=$duplicates"
if {$cross_count == 0 || $missing || $duplicates} {
    error "Failed the final face-to-face connectivity checks"
}

read_vcd -scope verify_aes/dut $::env(AES_GATE_VCD)
report_activity_annotation
report_power -digits 10 > $output/power.rpt
report_power -instances [get_cells -hierarchical *] -digits 10 > $output/instance-power.rpt
puts "AES_ROUTE_AUDIT_COMPLETE"
exit
