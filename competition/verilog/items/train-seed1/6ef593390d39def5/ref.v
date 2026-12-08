module block_10010a (
    input clk,
    input reset_n,
    input shift,
    input sin,
    output reg [3:0] data
);
  always @(posedge clk) begin
    if (!reset_n) data <= 4'd0;
    else if (shift) data <= {sin, data[3:1]};
  end
endmodule
