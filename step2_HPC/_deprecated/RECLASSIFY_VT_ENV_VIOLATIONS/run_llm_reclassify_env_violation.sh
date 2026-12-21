#!/bin/bash
#SBATCH --job-name=env_reclassify
#SBATCH --array=1-10
#SBATCH --partition=gpunormal
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --output=reclassify_env_outputs/logs/task_%j_%a.out
#SBATCH --error=reclassify_env_outputs/logs/task_%j_%a.err

WORKDIR=/gpfs/home/fl488/process_bill_text/RECLASSIFY_VT_ENV_VIOLATIONS
mkdir -p $WORKDIR/reclassify_env_outputs/logs
cd $WORKDIR

module purge
module load anaconda3
module load cuda/toolkit/12.9.0

source /apps/spack/apps-2025/linux-rhel9-x86_64_v3/none-none/anaconda3/2023.09-0-k3at/etc/profile.d/conda.sh
conda activate llama_cuda

export LD_LIBRARY_PATH="/apps/spack/apps-2025/linux-rhel9-x86_64_v3/none-none/cuda/12.9.0-xsr6/lib64:$LD_LIBRARY_PATH"

echo "Starting task ${SLURM_ARRAY_TASK_ID} of ${SLURM_ARRAY_TASK_COUNT} on $(hostname)"
python llm_reclassify_env_violation.py
echo "Task ${SLURM_ARRAY_TASK_ID} complete"
