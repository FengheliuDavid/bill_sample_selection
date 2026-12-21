#!/bin/bash
#SBATCH --job-name=womens_health_flag
#SBATCH --partition=gpunormal
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --output=ADD_flag_women_health/logs/task_%j.out
#SBATCH --error=ADD_flag_women_health/logs/task_%j.err

WORKDIR=/gpfs/home/fl488/process_bill_text
mkdir -p $WORKDIR/ADD_flag_women_health/logs
cd $WORKDIR

module purge
module load anaconda3
module load cuda/toolkit/12.9.0

source /apps/spack/apps-2025/linux-rhel9-x86_64_v3/none-none/anaconda3/2023.09-0-k3at/etc/profile.d/conda.sh
conda activate llama_cuda_qwen

export LD_LIBRARY_PATH="/apps/spack/apps-2025/linux-rhel9-x86_64_v3/none-none/cuda/12.9.0-xsr6/lib64:$LD_LIBRARY_PATH"

echo "Starting on $(hostname)"
python ADD_flag_women_health/flag_womens_health_qwen.py
echo "Done"
