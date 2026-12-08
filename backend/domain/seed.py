def seed(conn):
    conn.execute(
        "INSERT INTO study_desks(code,room,rear_clearance_mm,keyboard_width_mm) "
        "VALUES ('R-E07','临河室东墙第七桌',130,310) ON CONFLICT DO NOTHING"
    )
    for code, machine, base, width, height in (
        ("FELT-L","PS-331",45,400,220), ("FELT-M","PS-332",100,520,260), ("FELT-H","PS-333",55,520,320),
    ):
        conn.execute(
            "INSERT INTO felt_screens(code,serial,base_depth_mm,width_mm,height_mm) "
            "VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", (code,machine,base,width,height),
        )
    for width in (270,310,370):
        for height in (180,220,260,320):
            for angle in (0,30,60):
                drop=2.6+height/82-width/285+angle/29-(angle/60)**2
                conn.execute(
                    "INSERT INTO quiet_fit_trials(code,keyboard_width_mm,height_mm,dial_angle,reading_delta) "
                    "VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                    (f"Q-{width}-{height}-{angle}",width,height,angle,drop),
                )
