require 'sketchup.rb'

module PipClawManagedBuild
  extend self

  def build(entities, context)
    g = context['geometry']
    phase = context['phase_group']
    root = context['project_root']

    # Place second identical drawer instance in the right bay (X=852..1380, Y=2..20, Z=20..380)
    # Leaves 4 mm symmetrical center reveal at X=848..852 (centered at X=850) and 2 mm outer reveals
    tr = g.translation_mm([852, 2, 20])
    right_drawer = PipClawManagedProject.instantiate_archetype(
      phase,
      entities,
      root,
      'tv_stand_drawer_unit',
      tr,
      {
        'system_id' => 'lower_drawer_pair',
        'source_cue' => 'right inset drawer with centered upper horizontal bar pull matching left drawer in 1100x400 mm lower unit',
        'expected_transform' => tr.to_a
      }
    )
    right_drawer.name = 'TVStand_Drawer_Right' if right_drawer.respond_to?(:name=)

    {
      'replicated_instances' => 1,
      'system_id' => 'lower_drawer_pair',
      'right_drawer_origin_mm' => [852, 2, 20],
      'right_drawer_pid' => right_drawer.respond_to?(:persistent_id) ? right_drawer.persistent_id : nil
    }
  end
end
