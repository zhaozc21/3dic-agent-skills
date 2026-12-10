# Native routing starts from an isolated die and its virtual F2F ports.
set tier $::env(AES_ROUTE_TIER)
set platform $::env(AES_TIER_PLATFORM)
set prepared $::env(AES_PREP_DIR)
set out $::env(AES_ROUTE_DIR)
set stage $::env(AES_ROUTE_STAGE)
if {$tier eq "bottom"} {
    set max_layer M10
    set floorplan $prepared/bottom.def
    if {[info exists ::env(AES_LOWER_BOND_ESCAPE)] && $::env(AES_LOWER_BOND_ESCAPE) eq "1"} {
        set max_layer M9
        set floorplan $prepared/bottom-escape.def
    }
    read_lef $platform/lef/NangateOpenCellLibrary.tech21.lef
    read_lef $platform/lef_bottom/NangateOpenCellLibrary.macro.mod.bottom.lef
} elseif {$tier eq "upper"} {
    set max_layer M9
    set floorplan $prepared/upper-canonical.def
    read_lef $platform/../nangate45/lef/NangateOpenCellLibrary.tech.lef
    read_lef $prepared/upper.lef
} else {
    error "Unknown die $tier"
}
read_liberty $platform/lib_$tier/NangateOpenCellLibrary_typical.$tier.lib
if {$stage eq "detail"} {
    read_def $out/placed.def
    set_routing_layers -signal M2-$max_layer
    read_guides $out/route.guide
} else {
    read_def $floorplan
    set block [ord::get_db_block]
    if {[info exists ::env(AES_CELL_CHANGES)]} {
        set db [ord::get_db]
        set file [open $::env(AES_CELL_CHANGES) r]
        if {[gets $file] ne "tier\tinstance\tmaster\tdx_dbu\tdy_dbu"} {
            error "Invalid sizing and spread override header"
        }
        set applied {}
        while {[gets $file row] >= 0} {
            lassign [split $row "\t"] target name master dx dy
            if {$target ne $tier} {continue}
            set inst [$block findInst $name]
            if {$name eq "" || $inst eq "NULL" || [dict exists $applied $name] ||
                ![string is integer -strict $dx] || ![string is integer -strict $dy]} {
                error "Invalid placement override $row"
            }
            if {$master ne "="} {
                set replacement [$db findMaster $master]
                if {$replacement eq "NULL" || ![string match *_$tier $master]} {
                    error "Invalid tier or master in $row"
                }
                $inst swapMaster $replacement
            }
            lassign [$inst getLocation] x y
            $inst setLocation [expr {$x + $dx}] [expr {$y + $dy}]
            dict set applied $name 1
        }
        close $file
        if {[dict size $applied]} {
            detailed_placement -max_displacement {4 4}
        }
    }
    check_placement -verbose
    write_def $out/placed.def
    set_routing_layers -signal M2-$max_layer
    pin_access
    set ::env(AES_GRT_NATIVE_EDGES) [file normalize $out/grt-edges.tsv]
    global_route -guide_file $out/route.guide -congestion_report_file $out/congestion.rpt \
        -allow_congestion -congestion_iterations 30 -verbose
}
if {$stage ne "global"} {
    set flags {}
    if {$stage eq "both"} {lappend flags -no_pin_access}
    set seed_name AES_DETAIL_SEED_[string toupper $tier]
    if {[info exists ::env($seed_name)]} {
        set seed $::env($seed_name)
        if {![string is integer -strict $seed] || $seed < 0} {error "Invalid detailed-route seed"}
        lappend flags -or_seed $seed -or_k 0.25
    }
    detailed_route -output_drc $out/detail.drc -droute_end_iter 15 -verbose 1 {*}$flags
    if {![design_is_routed -verbose]} {error "Unrouted nets in isolated $tier die"}
    write_def $out/routed.def
}
exit
