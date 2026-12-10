# Materialize the tier ownership of standard-cell power and ground pins.
proc aes_power_pins {bind} {
    set block [ord::get_db_block]
    set supplies {}
    foreach {net_name expected_type} {BOT_VDD POWER BOT_VSS GROUND TOP_VDD POWER TOP_VSS GROUND} {
        set net [$block findNet $net_name]
        if {$net eq "NULL" || [$net getSigType] ne $expected_type || ![$net isSpecial]} {
            error "Tier supply $net_name is missing or has the wrong type"
        }
        dict set supplies $net_name $net
    }
    set connected {}
    set added 0
    foreach inst [$block getInsts] {
        set master [[$inst getMaster] getName]
        if {![regexp {_(bottom|upper)$} $master -> tier]} {
            error "Cannot assign tier of $master"
        }
        set prefix [expr {$tier eq "bottom" ? "BOT" : "TOP"}]
        foreach term [$inst getITerms] {
            set pin [$term getMTerm]
            set name [$pin getName]
            if {[list $name [$pin getSigType]] ni {{VDD POWER} {VSS GROUND}}} {continue}
            set bank ${prefix}_$name
            set target [dict get $supplies $bank]
            if {$bind && [$term getNet] eq "NULL"} {
                $term connect $target
                incr added
            }
            if {$bind} {$term setSpecial}
            if {[$term getNet] ne $target || ![$term isSpecial]} {
                error "Missing or wrong supply on [$inst getName]/$name, expected $bank"
            }
            dict incr connected $bank
        }
    }
    foreach net_name [dict keys $supplies] {
        if {![dict exists $connected $net_name]} {error "No standard-cell terminals on $net_name"}
    }
    puts "AES_SUPPLY_PINS connected=$connected added=$added"
}
