module block_fecfe1 (
    input clk,
    input reset_n,
    input shift,
    input sin,
    output reg [6:0] data
);
  always @(posedge clk) begin
    if (!reset_n) data <= 7'd0;
    else if (shift) data <= {sin, data[6:1]};
  end
endmodule
