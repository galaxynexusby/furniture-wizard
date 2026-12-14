require 'sketchup.rb'

module PipClawManagedBuild
  extend self

  def build(entities, context)
    g = context['geometry']
    phase = context['phase_group']
    root = context['project_root']

    tr_front = g.translation_mm([852, 2, 20])
    right_front = PipClawManagedProject.instantiate_archetype(
      phase,
      entities,
      root,
      'ocl_drawer_front',
      tr_front,
      {
        'system_id' => 'ocl_drawer_front_pair',
        'source_cue' => 'right inset drawer front (528x360x18) with 4 mm center reveal at X=850',
        'expected_transform' => tr_front.to_a
      }
    )
    right_front.name = 'TVStand_OCL_Drawer_Front_Right' if right_front.respond_to?(:name=)

    tr_box = g.translation_mm([872, 20, 31])
    right_box = PipClawManagedProject.instantiate_archetype(
      phase,
      entities,
      root,
      'ocl_drawer_box',
      tr_box,
      {
        'system_id' => 'ocl_drawer_box_pair',
        'source_cue' => 'right drawer box (497x350x195) centered in right 523 mm bay with 13 mm slide clearances',
        'expected_transform' => tr_box.to_a
      }
    )
    right_box.name = 'TVStand_OCL_Drawer_Box_Right' if right_box.respond_to?(:name=)

    {
      'replicated_instances' => 2,
      'right_front_origin_mm' => [852, 2, 20],
      'right_box_origin_mm' => [872, 20, 31]
    }
  end
end
