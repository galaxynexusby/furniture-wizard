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
    phase = context['phase_group']

    mat_shadow = ensure_material(model, 'TVStand_Shadow_Reveal', [46, 44, 42])
    mat_steel  = ensure_material(model, 'TVStand_Hardware_Steel', [156, 162, 168])

    variant_grp = entities.add_group
    variant_grp.name = 'TVStand_Reveal_And_Hardware_Variants'
    ve = variant_grp.entities

    # 1. Inset drawer shadow-gap reveal strips at Y=20..22 (strictly behind drawer fronts, flush with divider front)
    # Center 4 mm vertical seam (X=848..852) and 2 mm outer perimeter reveals
    g.box(ve, 'Shadow_Reveal_Center_Vert', [848, 20, 18],  [4, 2, 364], mat_shadow)
    g.box(ve, 'Shadow_Reveal_Left_Vert',   [318, 20, 18],  [2, 2, 364], mat_shadow)
    g.box(ve, 'Shadow_Reveal_Right_Vert',  [1380, 20, 18], [2, 2, 364], mat_shadow)
    g.box(ve, 'Shadow_Reveal_Top_Left',    [320, 20, 380], [528, 2, 2], mat_shadow)
    g.box(ve, 'Shadow_Reveal_Top_Right',   [852, 20, 380], [528, 2, 2], mat_shadow)
    g.box(ve, 'Shadow_Reveal_Bot_Left',    [320, 20, 18],  [528, 2, 2], mat_shadow)
    g.box(ve, 'Shadow_Reveal_Bot_Right',   [852, 20, 18],  [528, 2, 2], mat_shadow)

    # 2. Telescopic side-mount drawer slide rails inside both cavities (12 mm profile, Z=110..145)
    g.box(ve, 'Drawer_Slide_LeftBay_L',  [318, 25, 110],  [12, 340, 35], mat_steel)
    g.box(ve, 'Drawer_Slide_LeftBay_R',  [829, 25, 110],  [12, 340, 35], mat_steel)
    g.box(ve, 'Drawer_Slide_RightBay_L', [859, 25, 110],  [12, 340, 35], mat_steel)
    g.box(ve, 'Drawer_Slide_RightBay_R', [1370, 25, 110], [12, 340, 35], mat_steel)

    # 3. Four brushed-steel shelf support pins under Left_Bay_Middle_Shelf (Z=202..210)
    g.box(ve, 'Shelf_Pin_Front_Left',  [36,  55, 202], [8, 10, 8], mat_steel)
    g.box(ve, 'Shelf_Pin_Back_Left',   [36, 335, 202], [8, 10, 8], mat_steel)
    g.box(ve, 'Shelf_Pin_Front_Right', [292, 55, 202], [8, 10, 8], mat_steel)
    g.box(ve, 'Shelf_Pin_Back_Right',  [292, 335, 202], [8, 10, 8], mat_steel)

    if PipClawManagedProject.respond_to?(:register_variant)
      PipClawManagedProject.register_variant(
        phase,
        variant_grp,
        {
          'id' => 'drawer_shadow_reveals_and_hardware',
          'kind' => 'inset_reveal_and_shelf_hardware',
          'source_cue' => 'crisp vertical seam between the two drawers, inset perimeter framing reveals, and left open shelf support pins'
        }
      )
    end

    {
      'variant_pid' => variant_grp.persistent_id,
      'shadow_strips' => 7,
      'drawer_slides' => 4,
      'shelf_pins' => 4
    }
  end
end
