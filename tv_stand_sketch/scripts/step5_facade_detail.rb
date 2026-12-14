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

    mat_shadow  = ensure_material(model, 'TVStand_Shadow_Reveal', [46, 44, 42])
    mat_handle  = ensure_material(model, 'TVStand_Handle_BrushedMetal', [110, 116, 124])
    mat_steel   = ensure_material(model, 'TVStand_Hardware_Steel', [156, 162, 168])

    detail = entities.add_group
    detail.name = 'TVStand_Finishing_Details'
    de = detail.entities

    # 1. Forward-recessed dark shadow-gap groove strips (Y=3.5..20, 1.5 mm behind Y=2 drawer fronts)
    # Ensures crisp separation of the two drawers at X=850 and clean perimeter reveals from oblique 3D angles
    g.box(de, 'Front_Seam_Center_Shadow', [848.5, 3.5, 18.0],  [3.0, 16.5, 364.0], mat_shadow)
    g.box(de, 'Front_Seam_Left_Shadow',   [318.5, 3.5, 18.0],  [1.0, 16.5, 364.0], mat_shadow)
    g.box(de, 'Front_Seam_Right_Shadow',  [1380.5, 3.5, 18.0], [1.0, 16.5, 364.0], mat_shadow)
    g.box(de, 'Front_Seam_Top_Left',      [320.0, 3.5, 380.5], [528.0, 16.5, 1.0], mat_shadow)
    g.box(de, 'Front_Seam_Top_Right',     [852.0, 3.5, 380.5], [528.0, 16.5, 1.0], mat_shadow)
    g.box(de, 'Front_Seam_Bot_Left',      [320.0, 3.5, 18.5],  [528.0, 16.5, 1.0], mat_shadow)
    g.box(de, 'Front_Seam_Bot_Right',     [852.0, 3.5, 18.5],  [528.0, 16.5, 1.0], mat_shadow)

    # 2. Hollow brushed-metal handle mounting escutcheon collars (Y=0..2, surrounding 10x8 mm standoffs cleanly)
    post_xs = [504, 654, 1036, 1186]
    post_xs.each_with_index do |px, idx|
      outer = [[px - 2, 331], [px + 12, 331], [px + 12, 343], [px - 2, 343]]
      hole  = [[px, 333], [px + 10, 333], [px + 10, 341], [px, 341]]
      g.profile_with_holes(de, "Handle_Escutcheon_#{idx + 1}", outer, [hole], 2.0, 'xz', 0.0, mat_handle)
    end

    # 3. Concealed interior structural rear corner brackets inside lower cabinet (Y=380..396, Z=362..382)
    g.box(de, 'Rear_Bracket_Left_V',  [318, 380, 362], [3, 16, 20], mat_steel)
    g.box(de, 'Rear_Bracket_Left_H',  [321, 380, 379], [17, 16, 3], mat_steel)
    g.box(de, 'Rear_Bracket_Right_V', [1379, 380, 362], [3, 16, 20], mat_steel)
    g.box(de, 'Rear_Bracket_Right_H', [1362, 380, 379], [17, 16, 3], mat_steel)

    item = PipClawManagedProject.register_unique_detail(
      phase,
      detail,
      {
        'id' => 'tv_stand_finishing_reveals_and_escutcheons',
        'kind' => 'drawer_seam_and_handle_detail',
        'source_cue' => 'crisp vertical dividing line between the two drawers, perimeter inset shadow lines, and horizontal bar pull mountings',
        'host' => 'lower_cabinet_1100x400'
      }
    )

    {
      'created' => 1,
      'unique_details' => [item],
      'shadow_grooves' => 7,
      'handle_escutcheons' => 4,
      'rear_brackets' => 4
    }
  end
end
