# Generate isolated benchmarks from an unrouted, two-tier CTS handoff.
set platform $::env(AES_TIER_PLATFORM)
set out $::env(AES_PREP_DIR)
set requested_tier $::env(AES_PREP_TIER)
read_lef $platform/lef/NangateOpenCellLibrary.tech21.lef
read_lef $platform/lef_bottom/NangateOpenCellLibrary.macro.mod.bottom.lef
read_lef $platform/lef_upper/NangateOpenCellLibrary.macro.mod.upper.lef
read_def "$::env(AES_CTS_PREFIX).def"
source [file join [file dirname [info script]] power_pins.tcl]
aes_power_pins 1
if {$requested_tier eq "bottom"} {write_def $out/stack.def}

set block [ord::get_db_block]
set die [$block getDieArea]
set scale [$block getDbUnitsPerMicron]
set pitch [expr {round(3.2 * $scale)}]
set pad [expr {round(0.4 * $scale)}]
set origin_x [expr {round(0.095 * $scale)}]
set origin_y [expr {round(0.070 * $scale)}]
set overrides {}
if {[info exists ::env(AES_CONTACT_OVERRIDES)]} {
    set source [open $::env(AES_CONTACT_OVERRIDES) r]
    if {[gets $source] ne "net	x_dbu	y_dbu"} {error "Invalid contact override header"}
    while {[gets $source line] >= 0} {
        lassign [split $line "\t"] name x y
        if {$name eq "" || ![string is integer -strict $x] || ![string is integer -strict $y]
                || [dict exists $overrides $name]} {
            error "Invalid contact override $line"
        }
        dict set overrides $name [list $x $y]
    }
    close $source
}
set reserved {}
dict for {name site} $overrides {
    lassign $site x y
    if {$x - $pad < [$die xMin] || $y - $pad < [$die yMin] ||
        $x + $pad > [$die xMax] || $y + $pad > [$die yMax] ||
        ($x - $origin_x) % ($pitch / 2) != 0 || ($y - $origin_y) % ($pitch / 2) != 0 ||
        [dict exists $reserved $site]} {
        error "Invalid or occupied F2F site $site for $name"
    }
    dict set reserved $site $name
}
proc port_tier {port} {
    foreach pin [$port getBPins] {
        foreach box [$pin getBoxes] {
            if {[string match *_m [[$box getTechLayer] getName]]} {return upper}
        }
    }
    return bottom
}
set sites {}
set contacts {}
foreach net [$block getNets] {
    if {[$net isSpecial] || [$net getSigType] in {POWER GROUND}} {continue}
    set name [$net getName]
    set tiers {}
    set drivers {}
    set xs {}
    set ys {}
    foreach term [$net getITerms] {
        set inst [$term getInst]
        set master [[$inst getMaster] getName]
        if {![regexp {_(bottom|upper)$} $master -> tier]} {error "Unknown tier for $master"}
        dict set tiers $tier 1
        if {[[$term getMTerm] getIoType] eq "OUTPUT"} {dict set drivers $tier 1}
        lassign [$inst getLocation] x y
        lappend xs $x
        lappend ys $y
    }
    foreach port [$net getBTerms] {
        set tier [port_tier $port]
        dict set tiers $tier 1
        if {[$port getIoType] eq "INPUT"} {dict set drivers $tier 1}
        foreach pin [$port getBPins] {
            foreach box [$pin getBoxes] {
                lappend xs [expr {([$box xMin] + [$box xMax]) / 2}]
                lappend ys [expr {([$box yMin] + [$box yMax]) / 2}]
            }
        }
    }
    if {[dict size $tiers] != 2} {continue}
    if {[dict size $drivers] != 1} {error "Expected a single drive tier for $name"}

    if {[dict exists $overrides $name]} {
        set site [dict get $overrides $name]
    } else {
        set median [expr {[llength $xs] / 2}]
        set median_x [lindex [lsort -integer $xs] $median]
        set median_y [lindex [lsort -integer $ys] $median]
        set gx [expr {round(double($median_x - $origin_x) / $pitch)}]
        set gy [expr {round(double($median_y - $origin_y) / $pitch)}]
        set site {}
        for {set radius 0} {$radius < 14 && $site eq {}} {incr radius} {
            for {set dx [expr {-$radius}]} {$dx <= $radius && $site eq {}} {incr dx} {
                for {set dy [expr {-$radius}]} {$dy <= $radius} {incr dy} {
                    if {max(abs($dx), abs($dy)) != $radius} {continue}
                    set x [expr {$origin_x + $pitch * ($gx + $dx)}]
                    set y [expr {$origin_y + $pitch * ($gy + $dy)}]
                    set key [list $x $y]
                    if {$x - $pad >= [$die xMin] && $y - $pad >= [$die yMin] &&
                        $x + $pad <= [$die xMax] && $y + $pad <= [$die yMax] &&
                        ![dict exists $sites $key] && ![dict exists $reserved $key]} {
                        set site $key
                        break
                    }
                }
            }
        }
    }
    if {$site eq {} || [dict exists $sites $site]} {error "No vacant bond site for $name"}
    dict set sites $site $name
    dict set contacts $name [list {*}$site [lindex [dict keys $drivers] 0]]
}
dict for {name coord} $overrides {
    if {![dict exists $contacts $name]} {error "Contact override targets a noncrossing net $name"}
}
if {$requested_tier eq "bottom"} {
    set bonds [open $out/bonds.tsv w]
    puts $bonds "net\tx_dbu\ty_dbu"
    dict for {name details} $contacts {
        lassign $details x y driver
        puts $bonds "$name\t$x\t$y"
    }
    close $bonds
    set layer_name M10
    set opposite_supply TOP
} elseif {$requested_tier eq "upper"} {
    set layer_name M9_m
    set opposite_supply BOT
} else {
    error "Unknown isolated tier: $requested_tier"
}
set layer [[ord::get_db_tech] findLayer $layer_name]
foreach port [$block getBTerms] {
    if {[port_tier $port] ne $requested_tier} {odb::dbBTerm_destroy $port}
}
set index 0
dict for {name details} $contacts {
    lassign $details x y driver
    set net [$block findNet $name]
    set port [odb::dbBTerm_create $net HBT_[incr index]]
    $port setIoType [expr {$driver eq $requested_tier ? "OUTPUT" : "INPUT"}]
    $port setSigType [$net getSigType]
    set pin [odb::dbBPin_create $port]
    $pin setPlacementStatus FIRM
    odb::dbBox_create $pin $layer [expr {$x - $pad}] [expr {$y - $pad}] [expr {$x + $pad}] [expr {$y + $pad}]
}
foreach inst [$block getInsts] {
    if {![string match *_$requested_tier [[$inst getMaster] getName]]} {odb::dbInst_destroy $inst}
}
foreach net [$block getNets] {
    if {[string match ${opposite_supply}_* [$net getName]] ||
        ([llength [$net getITerms]] == 0 && [llength [$net getBTerms]] == 0)} {
        odb::dbNet_destroy $net
    }
}
write_def $out/$requested_tier.def
exit
