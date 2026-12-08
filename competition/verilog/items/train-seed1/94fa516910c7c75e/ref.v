module core_fec593 (
    input clk,
    input srst_n,
    input enable,
    input bit_in,
    output reg [5:0] word
);
  always @(posedge clk) begin
    if (!srst_n) word <= 6'd0;
    else if (enable) word <= {bit_in, word[5:1]};
  end
endmodule
