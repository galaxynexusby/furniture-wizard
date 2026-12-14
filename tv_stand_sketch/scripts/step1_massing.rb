require 'sketchup.rb'

module PipClawManagedBuild
  extend self

  def ensure_material(model, name, rgb)
    mat = model.materials[name] || model.materials.add(name)
    mat.color = Sketchup::Color.new(rgb[0], rgb[1], rgb[2])
    mat
  end

  def build(entities, context)
    g = context['geometry']
    model = context['model']

    mat_oak_thick = ensure_material(model, 'TVStand_Oak_36mm', [186, 144, 102])
    mat_oak_panel = ensure_material(model, 'TVStand_Oak_18mm', [204, 166, 124])
    mat_back_hdf  = ensure_material(model, 'TVStand_Back_HDF', [224, 210, 192])

    carcass = entities.add_group
    carcass.name = 'TVStand_Primary_Carcass'
    ce = carcass.entities

    # 1. Thick 36 mm outer L-frame (left side + upper top slab, 850 x 400 x 600 mm overall)
    upper_top = g.box(ce, 'Upper_Top_Slab_36mm', [0, 0, 564], [850, 400, 36], mat_oak_thick)
    left_side = g.box(ce, 'Left_Side_Panel_36mm', [0, 0, 0], [36, 400, 564], mat_oak_thick)

    # 2. Left open shelving bay (X = 36..300 mm, 18 mm boards)
    left_bottom = g.box(ce, 'Left_Bay_Bottom_18mm', [36, 0, 0], [264, 400, 18], mat_oak_panel)
    left_shelf  = g.box(ce, 'Left_Bay_Middle_Shelf_18mm', [36, 0, 210], [264, 400, 18], mat_oak_panel)

    # 3. Lower two-drawer cabinet carcass (1100 x 400 x 400 mm: X = 300..1400, Z = 0..400)
    lower_bottom = g.box(ce, 'Lower_Cabinet_Bottom_18mm', [300, 0, 0], [1100, 400, 18], mat_oak_panel)
    lower_top    = g.box(ce, 'Lower_Cabinet_Top_18mm', [300, 0, 382], [1100, 400, 18], mat_oak_panel)
    lower_left   = g.box(ce, 'Lower_Cabinet_Left_Side_18mm', [300, 0, 18], [18, 400, 364], mat_oak_panel)
    lower_right  = g.box(ce, 'Lower_Cabinet_Right_Side_18mm', [1382, 0, 18], [18, 400, 364], mat_oak_panel)
    lower_mid    = g.box(ce, 'Lower_Cabinet_Center_Divider_18mm', [841, 22, 18], [18, 374, 364], mat_oak_panel)
    lower_back   = g.box(ce, 'Lower_Cabinet_Back_4mm', [318, 396, 18], [1064, 4, 364], mat_back_hdf)

    # 4. Two vertical support risers between lower top (Z=400) and upper slab (Z=564)
    # Left riser inset 120 mm from X=300; right riser inset 100 mm from X=850 overhang
    riser_left  = g.box(ce, 'Upper_Left_Riser_18mm', [420, 0, 400], [18, 400, 164], mat_oak_panel)
    riser_right = g.box(ce, 'Upper_Right_Riser_18mm', [732, 0, 400], [18, 400, 164], mat_oak_panel)

    PipClawManagedProject.register_projection_subject(
      context['phase_group'],
      carcass,
      { 'id' => 'tv_stand_main', 'role' => 'focal_building' }
    )

    {
      'created_panels' => 12,
      'carcass_pid' => carcass.persistent_id,
      'dimensions_mm' => {
        'total_width' => 1400,
        'total_depth' => 400,
        'left_height' => 600,
        'right_height' => 400,
        'upper_top_width' => 850,
        'lower_unit_width' => 1100,
        'upper_slab_thickness' => 36
      },
      'part_pids' => {
        'upper_top' => upper_top.persistent_id,
        'left_side' => left_side.persistent_id,
        'left_bottom' => left_bottom.persistent_id,
        'left_shelf' => left_shelf.persistent_id,
        'lower_bottom' => lower_bottom.persistent_id,
        'lower_top' => lower_top.persistent_id,
        'lower_left' => lower_left.persistent_id,
        'lower_right' => lower_right.persistent_id,
        'lower_mid' => lower_mid.persistent_id,
        'lower_back' => lower_back.persistent_id,
        'riser_left' => riser_left.persistent_id,
        'riser_right' => riser_right.persistent_id
      }
    }
  end
end
