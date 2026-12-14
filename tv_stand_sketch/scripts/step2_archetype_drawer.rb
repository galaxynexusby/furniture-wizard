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

    mat_drawer_front = ensure_material(model, 'TVStand_Drawer_Front_Satin', [244, 242, 236])
    mat_drawer_box   = ensure_material(model, 'TVStand_Drawer_Box_Birch', [232, 218, 196])
    mat_handle_metal = ensure_material(model, 'TVStand_Handle_BrushedMetal', [110, 116, 124])

    defn = model.definitions.add('TVStand_Drawer_Unit')
    de = defn.entities

    # 1. Inset drawer front panel (528 x 18 x 360 mm)
    # Local origin [0,0,0] placed at world [320, 2, 20] (2 mm reveals top/bottom/outer, 4 mm center gap)
    g.box(de, 'Drawer_Front_Panel', [0, 0, 0], [528, 18, 360], mat_drawer_front)

    # 2. Recessed interior drawer box (488 x 340 x 220 mm, 13 mm slide clearance to center divider)
    g.box(de, 'Drawer_Box_Left_Side',  [20,  18, 15], [16, 340, 220], mat_drawer_box)
    g.box(de, 'Drawer_Box_Right_Side', [492, 18, 15], [16, 340, 220], mat_drawer_box)
    g.box(de, 'Drawer_Box_Back',       [36, 342, 15], [456, 16, 220], mat_drawer_box)
    g.box(de, 'Drawer_Box_Bottom',     [36,  18, 15], [456, 324, 12], mat_drawer_box)

    # 3. Horizontal bar pull handle centered near top of drawer front (180 mm wide)
    g.box(de, 'Handle_Left_Standoff',  [184, -16, 313], [10, 16, 8],  mat_handle_metal)
    g.box(de, 'Handle_Right_Standoff', [334, -16, 313], [10, 16, 8],  mat_handle_metal)
    g.box(de, 'Handle_Main_Bar',       [174, -24, 312], [180, 8, 10], mat_handle_metal)

    # Place archetype instance in the left drawer bay (X=320..848, Y=2..20, Z=20..380)
    prototype = entities.add_instance(defn, g.translation_mm([320, 2, 20]))
    prototype.name = 'TVStand_Drawer_Left'

    PipClawManagedProject.register_archetype(
      context['phase_group'],
      prototype,
      {
        'id' => 'tv_stand_drawer_unit',
        'family' => 'inset_drawer_with_bar_handle',
        'source_cue' => 'two identical inset drawers with top-centered horizontal bar handles in the 1100x400 mm lower cabinet'
      }
    )

    PipClawManagedProject.register_visible_detail(
      context['phase_group'],
      {
        'id' => 'drawer_front_and_bar_handle',
        'kind' => 'inset_drawer_unit',
        'source_cue' => 'glossy/satin inset drawer front with centered upper horizontal bar pull',
        'instances' => 2,
        'prototype' => 'tv_stand_drawer_unit',
        'host' => 'lower_cabinet_1100x400'
      }
    )

    {
      'archetype_id' => 'tv_stand_drawer_unit',
      'definition_name' => defn.name,
      'prototype_pid' => prototype.persistent_id,
      'drawer_front_mm' => [528, 18, 360],
      'handle_width_mm' => 180
    }
  end
end
