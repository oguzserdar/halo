module block_b0b80a (
    input clk,
    input reset,
    input ctl,
    output [1:0] flags
);
  reg [1:0] st;
  reg [1:0] o;
  always @(posedge clk) begin
    if (reset) st <= 2'd0;
    else
      case (st)
        2'd0: case (ctl) 1'd0: st <= 2'd1; 1'd1: st <= 2'd0; endcase
        2'd1: case (ctl) 1'd0: st <= 2'd1; 1'd1: st <= 2'd2; endcase
        2'd2: case (ctl) 1'd0: st <= 2'd0; 1'd1: st <= 2'd1; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 2'd0;
      2'd1: o = 2'd1;
      2'd2: o = 2'd1;
      default: o = 2'd0;
    endcase
  end
  assign flags = o;
endmodule
