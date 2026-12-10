# Keep sequential sinks distinct when cells on opposite dies share an XY location.
proc aes_capture_clock_sinks {path} {
    set stream [open $path w]
    foreach inst [[ord::get_db_block] getInsts] {
        set master [[$inst getMaster] getName]
        if {![regexp {^(S?DFF[A-Z_0-9]+)_(upper|bottom)$} $master -> type tier]} {
            continue
        }
        set clock_pin [$inst findITerm CK]
        if {$clock_pin eq "NULL" || [$clock_pin getNet] eq "NULL"} {
            error "Missing pre-CTS clock at [$inst getName]"
        }
        set key [list $type [$inst getOrient] {*}[$inst getLocation] [[$clock_pin getNet] getName]]
        puts $stream [list [$inst getName] $tier $key]
    }
    close $stream
}

proc aes_restore_clock_sinks {path} {
    set block [ord::get_db_block]
    set stream [open $path r]
    set peers {}
    set missing {}
    while {[gets $stream line] >= 0} {
        lassign $line name tier group
        set inst [$block findInst $name]
        if {$inst eq "NULL"} {error "CTS changed the sequential instance set at $name"}
        set pin [$inst findITerm CK]
        if {$pin eq "NULL"} {error "CTS removed clock pin $name/CK"}
        set net [$pin getNet]
        if {$net eq "NULL"} {
            lappend missing [list $name $pin $tier $group]
        } else {
            dict lappend peers $group [list $tier $net]
        }
    }
    close $stream

    set changes {}
    foreach item $missing {
        lassign $item name pin tier group
        set matches {}
        if {[dict exists $peers $group]} {
            foreach peer [dict get $peers $group] {
                lassign $peer peer_tier net
                if {$peer_tier ne $tier} {lappend matches $net}
            }
        }
        set matches [lsort -unique $matches]
        if {[llength $matches] != 1} {
            error "No unambiguous co-located opposite-tier clock peer for $name"
        }
        lappend changes [list $name $pin [lindex $matches 0]]
    }
    foreach change $changes {
        lassign $change name pin net
        $pin connect $net
        if {[$pin getNet] ne $net} {error "Clock connection did not bind for $name"}
        puts "AES_CLOCK_RECONNECTED $name [$net getName]"
    }
    puts "AES_CLOCK_RECONNECTED_COUNT [llength $changes]"
}
