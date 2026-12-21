#!/bin/bash
#SBATCH --job-name=bill_retry
#SBATCH --partition=gpunormal
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=60G
#SBATCH --output=llm_bill_selection_outputs/logs/retry_%j.out
#SBATCH --error=llm_bill_selection_outputs/logs/retry_%j.err

WORKDIR=/gpfs/home/fl488/process_bill_text
cd $WORKDIR

module purge
module load anaconda3
module load cuda/toolkit/12.9.0

source /apps/spack/apps-2025/linux-rhel9-x86_64_v3/none-none/anaconda3/2023.09-0-k3at/etc/profile.d/conda.sh
conda activate llama_cuda

export LD_LIBRARY_PATH="/apps/spack/apps-2025/linux-rhel9-x86_64_v3/none-none/cuda/12.9.0-xsr6/lib64:$LD_LIBRARY_PATH"

echo "Starting retry job on $(hostname)"
python 4b_llm_select_bills_retry.py
echo "Retry job complete"
